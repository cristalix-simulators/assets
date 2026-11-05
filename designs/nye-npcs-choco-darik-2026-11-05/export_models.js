async job => {
    if (Dialog.open) Dialog.open.hide();
    if (Project) { Project.saved = true; await Project.close(); }
    if (job.project) {
        Codecs.project.load(job.project, {name: job.name + '.bbmodel', path: job.path, no_file: true});
        const hitbox = Group.all.find(group => group.name === 'hitbox');
        if (!hitbox) throw new Error('Expected source hitbox');
        for (const animation of Animation.all) delete animation.animators[hitbox.uuid];
        hitbox.remove();
        // ModelEngine's inverted hull outline becomes opaque outer geometry
        // after Bedrock import. Preserve the 30 actual textured cubes.
        const outlines = Cube.all.filter(cube => cube.to.every((value, axis) => value < cube.from[axis]));
        if (outlines.length !== 28) throw new Error('Unexpected inverted hull count');
        outlines.forEach(cube => cube.remove());
        if (Cube.all.some(cube => cube.to.some((value, axis) => value < cube.from[axis]))) {
            throw new Error('Unsupported partially inverted cube');
        }
        const names = {full_body: 'Body', body: 'Torso', head: 'Head'};
        for (const group of Group.all) {
            if (names[group.name]) group.name = names[group.name];
            for (const animation of Animation.all) {
                if (animation.animators[group.uuid]) animation.animators[group.uuid].name = group.name;
            }
        }
        Formats.bedrock.convertTo();
    } else {
        Codecs.bedrock.load(job.geometry, {name: job.name, path: 'model.json', no_file: true});
        const texture = new Texture({name: 'texture.png'}).fromDataURL(job.texture).add(false);
        await texture.img.decode();
        texture.select();
        for (const cube of Cube.all) for (const face of Object.values(cube.faces)) {
            if (face.texture !== null) face.texture = texture.uuid;
        }
        AnimationCodec.codecs.bedrock.loadFile({json: job.animation, path: 'model.animation'});
    }
    for (const texture of Texture.all) await texture.img.decode();
    await new Promise(resolve => setTimeout(resolve, 150));
    if (Mesh.all.length) throw new Error('Unsupported mesh');
    if (Texture.all.length !== 1) throw new Error('Expected one texture');
    Project.geometry_name = job.name;
    for (const cube of Cube.all) if (!Number.isFinite(cube.inflate)) cube.inflate = 0;
    // Freeze each face's UV before changing physical cube dimensions.
    // Box UV otherwise derives its atlas layout from the new cube sizes.
    if (job.scale !== 1) {
        for (const cube of Cube.all) cube.setUVMode(false);
        Project.box_uv = false;
    }
    const geometry = Codecs.bedrock.compile({raw: true});
    // The cat already has Bedrock keyframes. Keep their exact timestamps:
    // re-exporting the imported first clip snaps its 120 Hz keys to 24 Hz.
    const animation = job.animation || AnimationCodec.codecs.bedrock.compileFile(Animation.all);
    const project = JSON.parse(Codecs.project.compile({absolute_paths: false}));
    const texture = 'data:image/png;base64,' + Texture.all[0].getBase64();
    for (const t of project.textures) {
        t.source = texture;
        t.name = 'texture.png';
        delete t.path;
        delete t.relative_path;
    }
    return {geometry, animation, project, texture, cubes: Cube.all.length, bones: Group.all.length};
}
