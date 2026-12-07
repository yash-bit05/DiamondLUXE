(function initRoyalDiamondScene() {
    const canvas = document.getElementById("diamond-bg");
    if (!canvas || typeof THREE === "undefined") return;

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(45, window.innerWidth / window.innerHeight, 0.1, 100);
    camera.position.z = 7.2;

    const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true });
    renderer.setSize(window.innerWidth, window.innerHeight);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));

    // 1. MASTER BRILLIANT-CUT 3D DIAMOND
    const diamondGroup = new THREE.Group();
    const crownGeo = new THREE.CylinderGeometry(1.15, 2.05, 0.68, 16);
    const pavilionGeo = new THREE.ConeGeometry(2.05, 2.45, 16);
    pavilionGeo.rotateX(Math.PI);

    const crystalMat = new THREE.MeshPhysicalMaterial({
        color: 0xe6f7ff,
        metalness: 0.25,
        roughness: 0.04,
        transmission: 0.55,
        transparent: true,
        opacity: 0.36,
        flatShading: true,
        clearcoat: 1.0
    });

    const edgeMat = new THREE.LineBasicMaterial({
        color: 0xf5d78e,
        transparent: true,
        opacity: 0.58
    });

    const crownMesh = new THREE.Mesh(crownGeo, crystalMat);
    crownMesh.position.y = 0.34;
    const crownEdges = new THREE.LineSegments(new THREE.EdgesGeometry(crownGeo), edgeMat);
    crownEdges.position.y = 0.34;

    const pavilionMesh = new THREE.Mesh(pavilionGeo, crystalMat);
    pavilionMesh.position.y = -1.225;
    const pavilionEdges = new THREE.LineSegments(new THREE.EdgesGeometry(pavilionGeo), edgeMat);
    pavilionEdges.position.y = -1.225;

    diamondGroup.add(crownMesh, crownEdges, pavilionMesh, pavilionEdges);
    diamondGroup.position.y = 0.35;
    scene.add(diamondGroup);

    // 2. DUAL GOLDEN ORBIT RINGS
    const ring1 = new THREE.Mesh(
        new THREE.TorusGeometry(3.05, 0.014, 16, 120),
        new THREE.MeshBasicMaterial({ color: 0xe5c171, transparent: true, opacity: 0.38 })
    );
    ring1.rotation.set(Math.PI / 2.4, 0.25, 0);
    scene.add(ring1);

    const ring2 = new THREE.Mesh(
        new THREE.TorusGeometry(3.45, 0.008, 16, 120),
        new THREE.MeshBasicMaterial({ color: 0xb8e2ff, transparent: true, opacity: 0.22 })
    );
    ring2.rotation.set(-Math.PI / 2.8, -0.35, 0);
    scene.add(ring2);

    // 3. 650+ SPARKLE PARTICLES
    const pCount = 650;
    const pPositions = new Float32Array(pCount * 3);
    const pColors = new Float32Array(pCount * 3);
    const cGold = new THREE.Color("#f5d78e");
    const cIce = new THREE.Color("#cceeff");

    for (let i = 0; i < pCount; i++) {
        pPositions[i * 3] = (Math.random() - 0.5) * 20;
        pPositions[i * 3 + 1] = (Math.random() - 0.5) * 16;
        pPositions[i * 3 + 2] = (Math.random() - 0.5) * 14;
        const c = Math.random() > 0.35 ? cGold : cIce;
        pColors[i * 3] = c.r;
        pColors[i * 3 + 1] = c.g;
        pColors[i * 3 + 2] = c.b;
    }

    const pGeo = new THREE.BufferGeometry();
    pGeo.setAttribute("position", new THREE.BufferAttribute(pPositions, 3));
    pGeo.setAttribute("color", new THREE.BufferAttribute(pColors, 3));
    const particles = new THREE.Points(
        pGeo,
        new THREE.PointsMaterial({ size: 0.042, vertexColors: true, transparent: true, opacity: 0.8 })
    );
    scene.add(particles);

    // 4. LIGHTING
    const goldLight = new THREE.PointLight(0xffe19c, 4.0, 25);
    goldLight.position.set(5, 6, 6);
    const iceLight = new THREE.PointLight(0x7dd3fc, 3.2, 25);
    iceLight.position.set(-5, -4, 5);
    scene.add(goldLight, iceLight, new THREE.AmbientLight(0xffffff, 0.8));

    let mouseX = 0, mouseY = 0;
    document.addEventListener("mousemove", (e) => {
        mouseX = (e.clientX / window.innerWidth - 0.5) * 1.4;
        mouseY = (e.clientY / window.innerHeight - 0.5) * 1.0;
    });

    const clock = new THREE.Clock();
    function animate() {
        requestAnimationFrame(animate);
        const t = clock.getElapsedTime();
        diamondGroup.rotation.y += 0.007;
        diamondGroup.rotation.x += (mouseY * 0.28 - diamondGroup.rotation.x) * 0.04;
        diamondGroup.rotation.z += (-mouseX * 0.18 - diamondGroup.rotation.z) * 0.04;
        diamondGroup.position.y = 0.35 + Math.sin(t * 1.3) * 0.16;

        ring1.rotation.z -= 0.003;
        ring2.rotation.z += 0.0022;
        particles.rotation.y += 0.0007;
        particles.rotation.x += 0.0003;

        camera.position.x += (mouseX * 0.4 - camera.position.x) * 0.03;
        camera.position.y += (-mouseY * 0.3 - camera.position.y) * 0.03;
        camera.lookAt(0, 0, 0);
        renderer.render(scene, camera);
    }
    animate();

    window.addEventListener("resize", () => {
        camera.aspect = window.innerWidth / window.innerHeight;
        camera.updateProjectionMatrix();
        renderer.setSize(window.innerWidth, window.innerHeight);
    });
})();

// 3D TILT FOR ALL LUXURY CARDS
document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll(".kpi-card, .diamond-card, .auth-box, .royal-card").forEach(card => {
        card.addEventListener("mousemove", (e) => {
            const rect = card.getBoundingClientRect();
            const rotX = (((e.clientY - rect.top) / rect.height) - 0.5) * -8;
            const rotY = (((e.clientX - rect.left) / rect.width) - 0.5) * 8;
            card.style.transform = `perspective(1000px) rotateX(${rotX}deg) rotateY(${rotY}deg) translateY(-5px)`;
        });
        card.addEventListener("mouseleave", () => {
            card.style.transform = "perspective(1000px) rotateX(0) rotateY(0) translateY(0)";
        });
    });
});