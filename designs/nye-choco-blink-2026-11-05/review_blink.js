async () => {
    const idle = Animation.all.find(a => a.name === 'idle');
    const eyeBone = Group.all.find(g => g.name === 'eyes');
    const head = Group.all.find(g => g.name === 'Head');
    const pupils = Cube.all.filter(c => ['eyes2', 'eyes3'].includes(c.parent.name));
    function pose(time) {
        Modes.options.animate.select(); idle.select();
        Animation.all.forEach(a => a.playing = a === idle);
        Timeline.setTime(time); Animator.preview(); Canvas.scene.updateMatrixWorld(true);
    }
    function vertices(cubes, transform = null) {
        const points = [];
        for (const cube of cubes) {
            const source = cube.mesh.geometry.getAttribute('position');
            for (let i = 0; i < source.count; i++) {
                const p = new THREE.Vector3().fromBufferAttribute(source, i).applyMatrix4(cube.mesh.matrixWorld);
                if (transform) p.applyMatrix4(transform);
                points.push(p.toArray());
            }
        }
        return points;
    }
    pose(0); const first = vertices(Cube.all);
    pose(4); const last = vertices(Cube.all);
    const seam = Math.max(...first.flatMap((v, i) => v.map((n, axis) => Math.abs(n-last[i][axis]))));
    const samples = [];
    for (const time of [0, 1.6, 1.64, 1.68, 1.71, 1.74, 1.8, 1.86, 3.9999, 4]) {
        pose(time);
        const points = vertices(pupils, head.mesh.matrixWorld.clone().invert());
        const box = new THREE.Box3().setFromPoints(points.map(p => new THREE.Vector3(...p)));
        samples.push({time, eye_scale: eyeBone.mesh.scale.toArray(), pupil_center_in_head: box.getCenter(new THREE.Vector3()).toArray()});
    }
    const preview = Preview.selected || Preview.all[0];
    const size = 400, span = 37;
    const camera = new THREE.OrthographicCamera(-span/2, span/2, span/2, -span/2, .1, 1000);
    camera.position.set(0, 16, -500); camera.lookAt(0, 16, 0); camera.updateProjectionMatrix();
    Canvas.ground_plane.visible = false; Canvas.outlines.visible = false;
    Canvas.scene.traverse(o => {if (o.isLine || o.isLineSegments || ['grid_group','outline_group'].includes(o.name)) o.visible = false;});
    const oldSize = preview.renderer.getSize(new THREE.Vector2()), ratio = preview.renderer.getPixelRatio();
    const background = Canvas.scene.background;
    Canvas.scene.background = new THREE.Color('#28323e');
    preview.renderer.setPixelRatio(1); preview.renderer.setSize(size, size, false);
    function capture(time) {
        pose(time);
        preview.renderer.setPixelRatio(1); preview.renderer.setSize(size, size, false);
        preview.renderer.render(Canvas.scene, camera);
        return preview.renderer.domElement.toDataURL('image/png');
    }
    const frames = [];
    for (let i = 0; i < 80; i++) frames.push(capture(i/20));
    const phases = {};
    for (const [name, time] of Object.entries({open: 1.6, closing: 1.64, closed: 1.71, opening: 1.8, reopened: 1.86})) phases[name] = capture(time);
    preview.renderer.setSize(oldSize.x, oldSize.y, false); preview.renderer.setPixelRatio(ratio);
    Canvas.scene.background = background;
    return {loop: idle.loop, duration: idle.length, seam_max_vertex_error: seam, samples, frames, phases};
}
