async job => {
    if (Dialog.open) Dialog.open.hide();
    if (Project) { Project.saved = true; await Project.close(); }
    Codecs.bedrock.load(job.geometry, {name: 'BeeSwarm token', path: 'model.json', no_file: true});
    Project.name = 'beeswarm-token';
    for (const entry of job.textures) {
        const texture = new Texture({name: entry.name}).fromDataURL(entry.source).add(false);
        await texture.img.decode();
    }
    await new Promise(resolve => setTimeout(resolve, 150));
    const main = Texture.all.find(t => t.name === job.default_texture);
    main.select();
    for (const cube of Cube.all) for (const face of Object.values(cube.faces)) {
        if (face.texture !== null) face.texture = main.uuid;
    }
    AnimationCodec.codecs.bedrock.loadFile({json: job.animation, path: 'model.animation'});
    Canvas.updateAll();
    const raw = Codecs.project.compile({absolute_paths: false});
    const editable = typeof raw === 'string' ? JSON.parse(raw) : raw;
    for (const texture of editable.textures) {
        delete texture.path;
        delete texture.relative_path;
        texture.source = job.textures.find(t => t.name === texture.name).source;
    }
    editable.name = 'beeswarm-token';
    const files = {'token.bbmodel': editable};
    const report = {
        version: Blockbench.version,
        archive: {bones: Group.all.length, cubes: Cube.all.length, textures: Texture.all.length,
            animations: Animation.all.map(a => ({name: a.name, length: a.length, loop: a.loop}))},
        texture_switches: [], animation_samples: []
    };
    // Reopen the editable artifact independently and use normal texture selection.
    Project.saved = true;
    await Project.close();
    Codecs.project.load(editable, {name: 'token.bbmodel', path: 'token.bbmodel', no_file: true});
    for (const texture of Texture.all) await texture.img.decode();
    await new Promise(resolve => setTimeout(resolve, 150));
    report.reopened_project = {format: Format.id, single_texture: Format.single_texture,
        bones: Group.all.length, cubes: Cube.all.length, textures: Texture.all.length,
        animations: Animation.all.map(a => a.name), default_texture: Texture.getDefault()?.name};
    if (!Format.single_texture) throw new Error('Expected single-texture Bedrock format');
    const preview = Preview.selected || Preview.all[0];
    Canvas.ground_plane.visible = false;
    Canvas.outlines.visible = false;
    settings.grids.value = false;
    Canvas.buildGrid();
    if (window.three_grid) three_grid.visible = false;
    settings.origin_size.value = 0;
    Canvas.show_gizmos = false;
    Canvas.show_element_markers = false;
    Canvas.updatePivotMarker();
    Modes.options.animate.select();
    function selectAnimation(name, time) {
        const selected = Animation.all.find(a => a.name === name);
        selected.select();
        Animation.all.forEach(a => a.playing = a === selected);
        Timeline.setTime(time);
        Animator.preview();
        Canvas.scene.updateMatrixWorld(true);
    }
    function capture(camera, size = 384, span = 21) {
        const target = new THREE.Vector3(0, 9, 0);
        const cam = new THREE.OrthographicCamera(-span/2, span/2, span/2, -span/2, .1, 2000);
        cam.position.copy(target).add(new THREE.Vector3(...camera));
        cam.lookAt(target);
        cam.updateProjectionMatrix();
        const oldSize = preview.renderer.getSize(new THREE.Vector2());
        const oldRatio = preview.renderer.getPixelRatio();
        const oldBg = Canvas.scene.background;
        const helpers = Canvas.scene.children.filter(o => ['grid_group', 'outline_group'].includes(o.name));
        const visibility = helpers.map(o => o.visible);
        helpers.forEach(o => o.visible = false);
        Canvas.scene.background = null;
        preview.renderer.setPixelRatio(1);
        preview.renderer.setSize(size, size, false);
        preview.renderer.setClearColor(0x000000, 0);
        preview.renderer.render(Canvas.scene, cam);
        const png = preview.renderer.domElement.toDataURL('image/png');
        preview.renderer.setSize(oldSize.x, oldSize.y, false);
        preview.renderer.setPixelRatio(oldRatio);
        Canvas.scene.background = oldBg;
        helpers.forEach((o, i) => o.visible = visibility[i]);
        return png;
    }
    for (const entry of job.textures) {
        const texture = Texture.all.find(t => t.name === entry.name);
        texture.select();
        Canvas.updateAllFaces();
        selectAnimation('idle', 0);
        await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
        const actual = Texture.getDefault()?.name;
        if (actual !== entry.name) throw new Error('Texture did not switch: ' + entry.name);
        report.texture_switches.push({requested: entry.name, actual});
        files['previews/variants/' + entry.name] = capture([-16, 6, -60], 384);
    }
    Texture.all.find(t => t.name === job.default_texture).select();
    Canvas.updateAllFaces();
    selectAnimation('idle', 0);
    for (const [name, camera] of Object.entries({front: [0, 0, -60], oblique: [-25, 12, -60],
        side: [-60, 0, -8], back: [0, 0, 60], back_oblique: [25, 12, 60]})) {
        files['previews/views/' + name + '.png'] = capture(camera, 640);
    }
    for (const [name, length, count] of [['idle', 5, 60], ['collect', 1.5, 30]]) {
        for (let frame = 0; frame <= count; frame++) {
            const time = frame * length / count;
            selectAnimation(name, time);
            const bone = Group.all.find(b => b.name === 'token');
            const bounds = new THREE.Box3().setFromObject(Project.model_3d);
            report.animation_samples.push({animation: name, time, matrix: bone.mesh.matrixWorld.toArray(),
                min: bounds.min.toArray(), max: bounds.max.toArray()});
            if (frame < count) files['previews/frames/' + name + '/' + String(frame).padStart(3, '0') + '.png'] = capture([-22, 10, -60], 360, 23);
        }
    }
    selectAnimation('idle', 0);
    // Keep the editor source selected on the screenshot token as well.
    report.default_texture = Texture.getDefault()?.name;
    report.client_tested = false;
    return {...report, files};
}
