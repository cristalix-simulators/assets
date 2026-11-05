async job => {
    if (Dialog.open) Dialog.open.hide();
    if (Project) {Project.saved = true; await Project.close();}
    if (job.project) {
        Codecs.project.load(job.project, {name: job.name + '.bbmodel', path: job.path, no_file: true});
    } else {
        Codecs.bedrock.load(job.geometry, {name: job.name, path: 'model.json', no_file: true});
        const texture = new Texture({name: 'texture.png'}).fromDataURL(job.texture).add(false);
        await texture.img.decode();
        texture.select();
        for (const cube of Cube.all) for (const face of Object.values(cube.faces)) {
            if (face.texture !== null) face.texture = texture.uuid;
        }
        if (job.animation) AnimationCodec.codecs.bedrock.loadFile({json: job.animation, path: 'model.animation'});
    }
    for (const texture of Texture.all) await texture.img.decode();
    await new Promise(resolve => setTimeout(resolve, 150));
    if (typeof unselectAll === 'function') unselectAll();
    Canvas.updateAll();
    const animations = Animation.all;
    const selected = animations.find(a => a.name === 'idle') || animations.find(a => /idle|stand|stay/i.test(a.name)) || animations[0];
    function pose(time, clip = selected) {
        if (clip) {
            Modes.options.animate.select(); clip.select(); animations.forEach(a => a.playing = a === clip);
            Timeline.setTime(time); Animator.preview();
        }
        Canvas.scene.updateMatrixWorld(true);
    }
    function getBounds() {
        const result = new THREE.Box3();
        for (const cube of Cube.all) {
            if (!cube.visibility || !cube.export) continue;
            if (Object.values(cube.faces).every(face => face.texture === null)) continue;
            if (Math.min(...cube.mesh.getWorldScale(new THREE.Vector3()).toArray().map(Math.abs)) < .000011) continue;
            const vertices = cube.mesh.geometry.getAttribute('position');
            for (let i = 0; i < vertices.count; i++) result.expandByPoint(new THREE.Vector3().fromBufferAttribute(vertices, i).applyMatrix4(cube.mesh.matrixWorld));
        }
        return result;
    }
    const poses = [], animatedBounds = new THREE.Box3();
    for (const clip of animations) {
        const count = clip.name === 'idle' ? Math.ceil(clip.length * 60) : 8;
        for (let i = 0; i <= count; i++) {
            const time = i === count ? clip.length : clip.length * i / count;
            pose(time, clip);
            const b = getBounds();
            if (![...b.min.toArray(), ...b.max.toArray()].every(Number.isFinite)) throw new Error('Invalid animation bounds');
            poses.push({animation: clip.name, time, min: b.min.toArray(), max: b.max.toArray()});
            if (clip.name === 'idle') animatedBounds.union(b);
        }
    }
    pose(0);
    const bounds = getBounds();
    Canvas.ground_plane.visible = false; Canvas.outlines.visible = false;
    settings.grids.value = false; Canvas.buildGrid();
    settings.origin_size.value = 0; Canvas.show_gizmos = false; Canvas.show_element_markers = false; Canvas.updatePivotMarker();
    const preview = Preview.selected || Preview.all[0], size = 600;
    const center = bounds.getCenter(new THREE.Vector3()), dimensions = bounds.getSize(new THREE.Vector3());
    const span = Math.max(...dimensions.toArray()) * 1.4;
    function capture(direction, fixedScale = false, framing = null) {
        const cameraSpan = framing ? Math.max(...framing.getSize(new THREE.Vector3()).toArray()) * 1.08 : fixedScale ? 48 : span;
        const target = framing ? framing.getCenter(new THREE.Vector3()) : fixedScale ? new THREE.Vector3(0, 22, 0) : center;
        const camera = new THREE.OrthographicCamera(-cameraSpan/2, cameraSpan/2, cameraSpan/2, -cameraSpan/2, .1, 10000);
        camera.position.copy(target).add(new THREE.Vector3(...direction).normalize().multiplyScalar(500));
        camera.lookAt(target); camera.updateProjectionMatrix();
        const oldSize = preview.renderer.getSize(new THREE.Vector2()), oldRatio = preview.renderer.getPixelRatio(), oldBackground = Canvas.scene.background;
        const helpers = Canvas.scene.children.filter(o => ['grid_group', 'outline_group'].includes(o.name));
        const visible = helpers.map(o => o.visible); helpers.forEach(o => o.visible = false);
        Canvas.scene.traverse(object => { if (object.isLine || object.isLineSegments) object.visible = false; });
        Canvas.scene.background = null; preview.renderer.setPixelRatio(1); preview.renderer.setSize(size, size, false);
        preview.renderer.setClearColor(0, 0); preview.renderer.render(Canvas.scene, camera);
        const data = preview.renderer.domElement.toDataURL('image/png');
        preview.renderer.setSize(oldSize.x, oldSize.y, false); preview.renderer.setPixelRatio(oldRatio); Canvas.scene.background = oldBackground;
        helpers.forEach((o, i) => o.visible = visible[i]);
        return data;
    }
    const files = {};
    if (!job.no_previews) files[job.name + '/scale-front.png'] = capture([0, 0, -1], true);
    if (!job.no_previews) for (const [label, angle] of Object.entries({front: [0, 6, -50], oblique: [28, 16, -45], reverse: [-28, 16, 45], side: [50, 8, 0]})) {
        files[job.name + '/' + label + '.png'] = capture(angle);
    }
    if (!job.no_previews) {
        const visibility = Cube.all.map(cube => cube.visibility);
        for (const cube of Cube.all) {
            let parent = cube.parent, belongsToHead = false;
            while (parent && parent !== 'root') {
                if (parent.name === 'Head') belongsToHead = true;
                parent = parent.parent;
            }
            cube.visibility = belongsToHead;
            cube.mesh.visible = belongsToHead;
        }
        files[job.name + '/head.png'] = capture([0, 0, -1], false, getBounds());
        Cube.all.forEach((cube, i) => { cube.visibility = visibility[i]; cube.mesh.visible = visibility[i]; });
    }
    if (selected && !job.no_previews) for (const time of [selected.length * .25, selected.length * .5, selected.length * .75]) {
        pose(time); files[job.name + '/idle-' + Math.round(time * 1000) + '.png'] = capture([28, 16, -45]);
    }
    return {name: job.name, source: job.path, format: Format.id, bones: Group.all.length, cubes: Cube.all.length,
        meshes: Mesh.all.length, texture_sizes: Texture.all.map(t => [t.name, t.width, t.height, t.uv_width, t.uv_height]),
        project_dimensions: [Project.texture_width, Project.texture_height],
        bounds: {min: bounds.min.toArray(), max: bounds.max.toArray(), size: dimensions.toArray()},
        animations: animations.map(a => ({name: a.name, length: a.length, loop: a.loop})), preview_animation: selected?.name,
        animated_idle_bounds: {min: animatedBounds.min.toArray(), max: animatedBounds.max.toArray()}, poses, client_tested: false, files};
}
