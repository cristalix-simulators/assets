async job => {
    if (Dialog.open) Dialog.open.hide();
    if (Project) { Project.saved = true; await Project.close(); }
    Codecs.project.load(job.project, {name: job.name + '.bbmodel', path: job.path, no_file: true});
    const hitbox = Group.all.find(group => group.name === 'hitbox');
    if (!hitbox) throw new Error('Expected service hitbox');
    for (const animation of Animation.all) delete animation.animators[hitbox.uuid];
    hitbox.remove();
    const outlines = Cube.all.filter(cube => cube.to.every((value, axis) => value < cube.from[axis]));
    if (outlines.length !== 28) throw new Error('Unexpected source outline count');
    outlines.forEach(cube => cube.remove());
    if (Cube.all.some(cube => cube.to.some((value, axis) => value < cube.from[axis]))) {
        throw new Error('Partially inverted cube');
    }
    const names = {full_body: 'Body', body: 'Torso', head: 'Head'};
    for (const group of Group.all) {
        if (names[group.name]) group.name = names[group.name];
        for (const animation of Animation.all) {
            if (animation.animators[group.uuid]) animation.animators[group.uuid].name = group.name;
        }
    }
    Formats.bedrock.convertTo();
    for (const texture of Texture.all) await texture.img.decode();
    await new Promise(resolve => setTimeout(resolve, 150));
    if (Mesh.all.length || Texture.all.length !== 1 || Cube.all.length !== 28) throw new Error('Unexpected source geometry');
    Project.geometry_name = job.name;
    Project.box_uv = false;
    for (const cube of Cube.all) {
        if (!Number.isFinite(cube.inflate)) cube.inflate = 0;
        cube.setUVMode(false);
    }
    const geometry = Codecs.bedrock.compile({raw: true});
    const animation = AnimationCodec.codecs.bedrock.compileFile(Animation.all);
    const project = JSON.parse(Codecs.project.compile({absolute_paths: false}));
    const texture = 'data:image/png;base64,' + Texture.all[0].getBase64();
    for (const t of project.textures) {
        t.source = texture; t.name = 'texture.png';
        delete t.path; delete t.relative_path;
    }
    return {geometry, animation, project, texture};
}
