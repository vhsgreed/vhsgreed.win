/* about page: a real 3D asset.
   A glass bubble with the diagonal double portrait inside it, a gold torus frame,
   and the skybox as a backdrop sphere seen through the glass.
   Pointer is tracked on the whole window, not just over the circle.
   Falls back to the flat portrait when WebGL is unavailable or motion is reduced. */
(function () {
  "use strict";
  var stage = document.getElementById("stage");
  var fallback = document.getElementById("fallback");
  if (!stage || typeof THREE === "undefined") return;

  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  var renderer;
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" });
  } catch (e) {
    return; // keep the CSS fallback
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(stage.clientWidth, stage.clientHeight, false);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  stage.appendChild(renderer.domElement);
  stage.classList.add("is-3d");
  if (fallback) fallback.hidden = true;

  var scene = new THREE.Scene();
  var camera = new THREE.PerspectiveCamera(38, stage.clientWidth / stage.clientHeight, 0.1, 100);
  camera.position.set(0, 0, 5.2);

  var root = new THREE.Group();
  scene.add(root);

  var loader = new THREE.TextureLoader();
  var pmrem = new THREE.PMREMGenerator(renderer);

  var skyTex = loader.load("img/skybox-reflection.png");
  skyTex.mapping = THREE.EquirectangularReflectionMapping;
  /* the env map can only be built once the image exists; doing it here throws
     (three reads image.width on a null image) */
  var envMap = null, envTargets = [];
  function applyEnv() {
    if (!envMap) return;
    envTargets.forEach(function (m) { m.envMap = envMap; m.needsUpdate = true; });
  }
  loader.load("img/skybox-reflection.png", function (tex) {
    tex.mapping = THREE.EquirectangularReflectionMapping;
    try { envMap = pmrem.fromEquirectangular(tex).texture; } catch (e) { envMap = null; }
    applyEnv();
    drawStatic();
  });

  /* backdrop sphere: the sky, only visible through the glass, so it reads as
     depth rather than as a flat sticker on the portrait */
  var skyMat = new THREE.MeshBasicMaterial({ map: skyTex, side: THREE.BackSide, depthWrite: false,
    transparent: true, opacity: 0.5, color: 0xbfc7d0 });
  var sky = new THREE.Mesh(new THREE.SphereGeometry(14, 48, 32), skyMat);
  scene.add(sky);

  /* the double portrait, composited once into a texture so the diagonal seam is
     the artwork, not a clip path */
  var portraitMat = new THREE.MeshBasicMaterial({ transparent: false });
  var disc = new THREE.Mesh(new THREE.CircleGeometry(1.36, 96), portraitMat);
  disc.position.z = 0.02;
  root.add(disc);

  function buildPortrait() {
    var size = 1024;
    var c = document.createElement("canvas");
    c.width = c.height = size;
    var ctx = c.getContext("2d");
    ctx.clearRect(0, 0, size, size);
    var pending = 2, done = function () {
      if (--pending) return;
      portraitMat.map = new THREE.CanvasTexture(c);
      portraitMat.map.colorSpace = THREE.SRGBColorSpace;
      portraitMat.needsUpdate = true;
      drawStatic();
    };
    var me = new Image(), monkey = new Image();
    /* the face covers the whole disc first, then the monkey is clipped over the left
       side with the same slanted seam the CSS used (41.2% top to 58.8% bottom).
       Drawing the two as opposite triangles leaves the bottom centre unpainted. */
    me.onload = function () {
      ctx.drawImage(me, 0, 0, size, size);
      done();
    };
    monkey.onload = function () {
      ctx.save();
      ctx.beginPath();
      ctx.moveTo(0, 0);
      ctx.lineTo(size * 0.412, 0);
      ctx.lineTo(size * 0.588, size);
      ctx.lineTo(0, size);
      ctx.closePath();
      ctx.clip();
      ctx.drawImage(monkey, 0, 0, size, size);
      ctx.restore();
      done();
    };
    me.src = "img/me.webp";
    monkey.src = "img/monkey.webp";
  }
  buildPortrait();

  /* gold frame, thick enough to have a highlight side */
  var gold = new THREE.MeshStandardMaterial({ color: 0xd9b26a, metalness: 1, roughness: 0.22 });
  envTargets.push(gold);
  var ring = new THREE.Mesh(new THREE.TorusGeometry(1.44, 0.05, 24, 140), gold);
  ring.position.z = 0.5;
  root.add(ring);
  var chromeMat = new THREE.MeshStandardMaterial({ color: 0xffe9c0, metalness: 1, roughness: 0.1 });
  envTargets.push(chromeMat);
  var ring2 = new THREE.Mesh(new THREE.TorusGeometry(1.44, 0.022, 16, 140), chromeMat);
  ring2.scale.set(1.05, 1.05, 1); ring2.position.z = 0.52;
  root.add(ring2);

  /* the bubble: transmission does the refraction, thickness gives it the denser
     centre that makes a sphere read as glass rather than as a film */
  var glass = new THREE.MeshPhysicalMaterial({
    color: 0xffffff, metalness: 0, roughness: 0.03, transmission: 1, thickness: 0.35,
    ior: 1.42, clearcoat: 1, clearcoatRoughness: 0.04,
    envMapIntensity: 0.28, transparent: true, opacity: 1, side: THREE.FrontSide
  });
  envTargets.push(glass);
  var bubble = new THREE.Mesh(new THREE.SphereGeometry(1.62, 72, 48), glass);
  bubble.position.z = 0.34;
  root.add(bubble);

  scene.add(new THREE.HemisphereLight(0xffffff, 0x33302c, 0.7));
  var key = new THREE.DirectionalLight(0xfff0d0, 1.6); key.position.set(2.5, 3, 4); scene.add(key);
  var rimLight = new THREE.DirectionalLight(0x88aaff, 0.8); rimLight.position.set(-3, -1, -2); scene.add(rimLight);

  /* pointer over the whole window */
  var target = { x: 0, y: 0 }, current = { x: 0, y: 0 };
  function onMove(e) {
    var w = window.innerWidth || 1, h = window.innerHeight || 1;
    target.x = Math.max(-1, Math.min(1, (e.clientX / w - 0.5) * 2));
    target.y = Math.max(-1, Math.min(1, (e.clientY / h - 0.5) * 2));
  }
  window.addEventListener("pointermove", onMove, { passive: true });
  window.addEventListener("pointerdown", onMove, { passive: true });

  function frame() {
    current.x += (target.x - current.x) * 0.08;
    current.y += (target.y - current.y) * 0.08;
    root.rotation.y = current.x * 0.55;
    root.rotation.x = current.y * 0.38;
    camera.position.x = current.x * 0.35;
    camera.position.y = -current.y * 0.28;
    camera.lookAt(0, 0, 0);
    sky.position.copy(camera.position);
    renderer.render(scene, camera);
    requestAnimationFrame(frame);
  }

  function drawStatic() { renderer.render(scene, camera); }

  var raf = null;
  function start() { if (reduce) { drawStatic(); } else if (!raf) { raf = requestAnimationFrame(frame); } }
  function stop() { if (raf) { cancelAnimationFrame(raf); raf = null; } }

  function resize() {
    var w = stage.clientWidth, h = stage.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h; camera.updateProjectionMatrix();
    drawStatic();          // always repaint at the new size
    if (!reduce && !raf) start();  // and make sure the loop is alive
  }
  window.addEventListener("resize", resize);

  if ("IntersectionObserver" in window) {
    new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { en.isIntersecting ? start() : stop(); });
    }, { threshold: 0.15 }).observe(stage);
  }

  // debug handle: lets the page be inspected without guessing
  window.__portrait3d = { renderer: renderer, scene: scene, camera: camera, root: root };

  resize();
  requestAnimationFrame(resize);
})();