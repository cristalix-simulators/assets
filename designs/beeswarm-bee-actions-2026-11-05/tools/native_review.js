async job => {
    if (Dialog.open) Dialog.open.hide();
    if (Project) {Project.saved = true; await Project.close();}
    Codecs.bedrock.load(job.geometry, {name: job.name, path: 'model.json', no_file: true});
    const textures = [];
    for (const entry of job.textures) {
        const texture = new Texture({name: entry.name}).fromDataURL(entry.source).add(false);
        await texture.img.decode();
        textures.push(texture);
    }
    await new Promise(resolve => setTimeout(resolve, 150));
    textures[0].select();
    for (const cube of Cube.all) for (const face of Object.values(cube.faces)) {
        if (face.texture !== null) face.texture = textures[0].uuid;
    }
    Canvas.updateAll();
    if (job.animation) AnimationCodec.codecs.bedrock.loadFile({json: job.animation, path: 'model.animation'});
    const files = {};
    const report = {version: Blockbench.version, name: job.name, bones: Group.all.length,
        cubes: Cube.all.length, textures: textures.length, clips: {}, client_tested: false};
    if (job.save_source) {
        const raw = Codecs.project.compile({absolute_paths: false});
        const editable = typeof raw === 'string' ? JSON.parse(raw) : raw;
        for (const texture of editable.textures) {
            delete texture.path; delete texture.relative_path;
            texture.source = job.textures.find(t => t.name === texture.name).source;
        }
        files[job.name + '.bbmodel'] = editable;
        Project.saved = true; await Project.close();
        Codecs.project.load(editable, {name: job.name + '.bbmodel', path: job.name + '.bbmodel', no_file: true});
        for (const texture of Texture.all) await texture.img.decode();
        await new Promise(resolve => setTimeout(resolve, 150));
        report.reopened = {format: Format.id, cubes: Cube.all.length, bones: Group.all.length,
            textures: Texture.all.length, animations: Animation.all.map(a => a.name)};
    }
    const preview = Preview.selected || Preview.all[0];
    Canvas.ground_plane.visible = false; Canvas.outlines.visible = false;
    settings.grids.value = false; Canvas.buildGrid();
    if (window.three_grid) three_grid.visible = false;
    settings.origin_size.value = 0; Canvas.show_gizmos = false; Canvas.show_element_markers = false;
    Canvas.updatePivotMarker();
    if (job.animation) Modes.options.animate.select();
    const frameBox = new THREE.LineSegments(
        new THREE.EdgesGeometry(new THREE.BoxGeometry(16, 16, 16)),
        new THREE.LineBasicMaterial({color: 0x65b8cc, transparent: true, opacity: .6})
    );
    frameBox.position.set(0, 8, 0); frameBox.visible = !!job.block_frame;
    Canvas.scene.add(frameBox);

    function pose(name, time) {
        if (job.animation) {
            const selected = Animation.all.find(a => a.name === name);
            selected.select(); Animation.all.forEach(a => a.playing = a === selected);
            Timeline.setTime(time); Animator.preview();
        }
        Canvas.scene.updateMatrixWorld(true);
    }
    function measure() {
        const box = new THREE.Box3();
        for (const cube of Cube.all) {
            const scale = cube.mesh.getWorldScale(new THREE.Vector3());
            // Animated zero scale is clamped to 1e-5 by Blockbench.
            if (Math.min(...scale.toArray().map(Math.abs)) < 1.01e-5) continue;
            const vertices = cube.mesh.geometry.getAttribute('position');
            for (let i = 0; i < vertices.count; i++) {
                box.expandByPoint(new THREE.Vector3().fromBufferAttribute(vertices, i).applyMatrix4(cube.mesh.matrixWorld));
            }
        }
        const body = Group.all.find(g => g.name === 'Body');
        const torso = Group.all.find(g => g.name === 'Torso');
        const forward = torso ? new THREE.Vector3(0, 0, -1).transformDirection(torso.mesh.matrixWorld).toArray() : null;
        const hidden = {};
        for (const name of ['Honey', 'PollenLeft', 'PollenRight']) {
            const group = Group.all.find(g => g.name === name);
            if (group) hidden[name] = group.mesh.getWorldScale(new THREE.Vector3()).toArray();
        }
        return {min: box.min.toArray(), max: box.max.toArray(), size: box.getSize(new THREE.Vector3()).toArray(),
            body_matrix: body?.mesh.matrixWorld.toArray(), forward, effects: hidden};
    }
    function capture(camera, size = 440, span = 25) {
        const target = new THREE.Vector3(0, 8, 0);
        const cam = new THREE.OrthographicCamera(-span/2, span/2, span/2, -span/2, .1, 2000);
        cam.position.copy(target).add(new THREE.Vector3(...camera)); cam.lookAt(target); cam.updateProjectionMatrix();
        const oldSize = preview.renderer.getSize(new THREE.Vector2()), oldRatio = preview.renderer.getPixelRatio();
        const oldBackground = Canvas.scene.background;
        const helpers = Canvas.scene.children.filter(o => ['grid_group', 'outline_group'].includes(o.name));
        const visibility = helpers.map(o => o.visible); helpers.forEach(o => o.visible = false);
        Canvas.scene.background = null; preview.renderer.setPixelRatio(1); preview.renderer.setSize(size, size, false);
        preview.renderer.setClearColor(0x000000, 0); preview.renderer.render(Canvas.scene, cam);
        const png = preview.renderer.domElement.toDataURL('image/png');
        preview.renderer.setSize(oldSize.x, oldSize.y, false); preview.renderer.setPixelRatio(oldRatio);
        Canvas.scene.background = oldBackground; helpers.forEach((o, i) => o.visible = visibility[i]);
        return png;
    }
    const allBounds = new THREE.Box3();
    const clips = job.animation ? Animation.all.map(a => ({name: a.name, length: a.length})) : [{name: 'static', length: 0}];
    for (const clip of clips) {
        const count = Math.max(1, Math.ceil(clip.length * (job.measure_fps || 240)));
        const union = new THREE.Box3(), selectedSamples = [];
        let firstMatrix, lastMatrix;
        for (let i = 0; i <= count; i++) {
            const time = i === count ? clip.length : clip.length * i / count;
            pose(clip.name, time);
            const current = measure();
            union.expandByPoint(new THREE.Vector3(...current.min)); union.expandByPoint(new THREE.Vector3(...current.max));
            if (i === 0) firstMatrix = current.body_matrix;
            if (i === count) lastMatrix = current.body_matrix;
            if (i % Math.max(1, Math.floor(count / 16)) === 0 || i === count) selectedSamples.push({time, ...current});
        }
        allBounds.union(union);
        report.clips[clip.name] = {length: clip.length, samples: count + 1, min: union.min.toArray(),
            max: union.max.toArray(), size: union.getSize(new THREE.Vector3()).toArray(), selected_samples: selectedSamples,
            body_endpoint_error: firstMatrix ? Math.max(...firstMatrix.map((v, i) => Math.abs(v - lastMatrix[i]))) : 0};
        if (job.render_clips?.includes(clip.name)) {
            const frames = Math.round(clip.length * 60);
            for (let frame = 0; frame < frames; frame++) {
                pose(clip.name, frame / 60);
                files['previews/' + job.name + '/frames/' + clip.name + '/' + String(frame).padStart(3, '0') + '.png'] = capture([28, 18, 45]);
            }
            for (const time of [0, clip.length * .25, clip.length * .5, clip.length * .75]) {
                pose(clip.name, time);
                const suffix = String(Math.round(time * 1000)).padStart(4, '0');
                files['previews/' + job.name + '/stills/' + clip.name + '-' + suffix + '.png'] = capture([28, 18, 45], 700);
                files['previews/' + job.name + '/stills/' + clip.name + '-' + suffix + '-side.png'] = capture([60, 0, 0], 700);
            }
        }
    }
    report.total_bounds = {min: allBounds.min.toArray(), max: allBounds.max.toArray(), size: allBounds.getSize(new THREE.Vector3()).toArray()};
    pose(job.animation ? 'idle' : 'static', 0);
    for (const [label, camera] of Object.entries({front: [0, 0, 60], oblique: [28, 18, 45], side: [60, 0, 0], back: [0, 0, -60]})) {
        files['previews/' + job.name + '/' + label + '.png'] = capture(camera, 700);
    }
    if (job.check_textures) {
        report.texture_switches = [];
        for (const texture of Texture.all) {
            texture.select();
            // The static hive imports as bedrock_block, which binds textures per face.
            // Override those bindings to preview the same whole-model skin swap as the game.
            if (!Format.single_texture) {
                for (const cube of Cube.all) for (const face of Object.values(cube.faces)) {
                    if (face.texture !== null) face.texture = texture.uuid;
                }
            }
            Canvas.updateAllFaces(); pose(job.animation ? 'idle' : 'static', 0);
            await new Promise(resolve => setTimeout(resolve, 20));
            report.texture_switches.push({name: texture.name, selected: Texture.getDefault()?.name,
                method: Format.single_texture ? 'selected_texture' : 'whole_model_face_assignment'});
            files['previews/' + job.name + '/textures/' + texture.name] = capture([28, 18, 45], 256);
        }
    }
    Canvas.scene.remove(frameBox);
    return {...report, files};
}
