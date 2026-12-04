// Background scene for the about page. Renders at 640x360 no matter how big the viewport is, then
// the CSS upscales it with nearest neighbour, so it reads like a game running behind the text rather
// than a glossy tech demo. The camera cuts between fixed shots on a timer, and every shot is framed
// so the middle of the screen stays dark and empty for the avatar and the copy.
(function () {
  "use strict";

  var canvas = document.getElementById("bg");
  if (!canvas || !window.THREE) return;

  var W = 640, H = 360;
  var renderer = new THREE.WebGLRenderer({ canvas: canvas, antialias: false });
  renderer.setPixelRatio(1);
  renderer.setSize(W, H, false);
  renderer.setClearColor(0x05070b, 1);

  var scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0x05070b, 0.016);

  var camera = new THREE.PerspectiveCamera(48, W / H, 0.1, 220);

  function rnd(a, b) { return a + Math.random() * (b - a); }

  // --- set -----------------------------------------------------------------------------------
  var floor = new THREE.Mesh(new THREE.PlaneGeometry(160, 110),
    new THREE.MeshStandardMaterial({ color: 0x0e1218, roughness: .95, metalness: .04 }));
  floor.rotation.x = -Math.PI / 2;
  scene.add(floor);

  var pillarGeo = new THREE.BoxGeometry(1.2, 20, 1.2);
  var pillarMat = new THREE.MeshStandardMaterial({ color: 0x171d26, roughness: .85 });
  [[-26, -9], [-26, 9], [-9, -9], [-9, 9], [9, -9], [9, 9], [26, -9], [26, 9]].forEach(function (p) {
    var m = new THREE.Mesh(pillarGeo, pillarMat);
    m.position.set(p[0], 10, p[1]);
    scene.add(m);
  });

  scene.add(new THREE.HemisphereLight(0x4d6a86, 0x080a0e, .45));

  // --- aquarium --------------------------------------------------------------------------------
  var TANK = new THREE.Vector3(-17, 5, 0);
  var tankGroup = new THREE.Group();
  tankGroup.position.copy(TANK);

  tankGroup.add(new THREE.Mesh(new THREE.BoxGeometry(12, 7.5, 7.5),
    new THREE.MeshPhysicalMaterial({ color: 0x6fd4ff, transparent: true, opacity: .06,
                                     roughness: .1, side: THREE.DoubleSide })));
  tankGroup.add(new THREE.Mesh(new THREE.BoxGeometry(11.7, 7.1, 7.2),
    new THREE.MeshBasicMaterial({ color: 0x0a3543, transparent: true, opacity: .18 })));
  tankGroup.add(new THREE.LineSegments(
    new THREE.EdgesGeometry(new THREE.BoxGeometry(12, 7.5, 7.5)),
    new THREE.LineBasicMaterial({ color: 0x2a6f8a, transparent: true, opacity: .5 })));
  tankGroup.add(new THREE.PointLight(0x54c8f0, 14, 22, 2));
  scene.add(tankGroup);

  // fish: one flattened cone per instance. At this resolution the silhouette is all that survives,
  // so the work went into the silhouette and the tail wag rather than polygon count.
  var FISH = 150;
  var fishGeo = new THREE.LatheGeometry([
    new THREE.Vector2(0, .95), new THREE.Vector2(.26, .62), new THREE.Vector2(.38, .2),
    new THREE.Vector2(.34, -.18), new THREE.Vector2(.2, -.52), new THREE.Vector2(0, -.8)
  ], 7);
  fishGeo.rotateX(Math.PI / 2);
  fishGeo.scale(1, 1, .62);
  var fish = new THREE.InstancedMesh(fishGeo,
    new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: .55, metalness: .1 }), FISH);
  fish.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  var fishState = [];
  for (var i = 0; i < FISH; i++) {
    fishState.push({ p: new THREE.Vector3(rnd(-5, 5), rnd(-3, 3), rnd(-3, 3)),
                     v: new THREE.Vector3(rnd(-1, 1), rnd(-.25, .25), rnd(-1, 1)).normalize(),
                     s: rnd(1.1, 2.3), ph: rnd(0, 6.28) });
    fish.setColorAt(i, new THREE.Color().setHSL(rnd(.45, .6), .62, rnd(.55, .8)));
  }
  fish.position.copy(TANK);
  scene.add(fish);

  var BUB = 90;
  var bubGeo = new THREE.BufferGeometry();
  var bubPos = new Float32Array(BUB * 3);
  var bubData = [];
  for (var b = 0; b < BUB; b++) {
    var d = { x: rnd(-5.4, 5.4), y: rnd(-3.4, 3.4), z: rnd(-3.2, 3.2), v: rnd(.5, 1.6) };
    bubData.push(d);
    bubPos[b * 3] = d.x; bubPos[b * 3 + 1] = d.y; bubPos[b * 3 + 2] = d.z;
  }
  bubGeo.setAttribute("position", new THREE.BufferAttribute(bubPos, 3));
  var bubbles = new THREE.Points(bubGeo,
    new THREE.PointsMaterial({ color: 0x8fd8ee, size: .1, transparent: true, opacity: .45 }));
  bubbles.position.copy(TANK);
  scene.add(bubbles);

  // --- flock ----------------------------------------------------------------------------------
  var BIRDS = 300;
  // two triangles as wings plus a body: the wing flap is a per instance Y scale, which at 640 wide
  // is indistinguishable from a skeleton animation and costs nothing
  var birdGeo = new THREE.TetrahedronGeometry(.42);
  birdGeo.scale(1, .45, 1);
  var birds = new THREE.InstancedMesh(birdGeo,
    new THREE.MeshStandardMaterial({ color: 0xdbe3ef, roughness: .75, flatShading: true }), BIRDS);
  birds.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  var birdState = [];
  for (var k = 0; k < BIRDS; k++) {
    birdState.push({ p: new THREE.Vector3(rnd(-8, 8), rnd(6, 13), rnd(-8, 8)),
                     v: new THREE.Vector3(rnd(-1, 1), rnd(-.2, .2), rnd(-1, 1)) });
  }
  var flockCentre = new THREE.Vector3(0, 9, 0);
  scene.add(birds);

  // --- shaft ----------------------------------------------------------------------------------
  var pool = new THREE.Mesh(new THREE.CircleGeometry(3.4, 28),
    new THREE.MeshStandardMaterial({ color: 0x12161c, roughness: .6, metalness: .2 }));
  pool.rotation.x = -Math.PI / 2;
  pool.position.set(25, .02, -4);
  scene.add(pool);

  var lampPos = new THREE.Vector3(25, 18, -4);
  var lamp = new THREE.Mesh(new THREE.SphereGeometry(.5, 12, 10),
    new THREE.MeshBasicMaterial({ color: 0xffeccd }));
  lamp.position.copy(lampPos);
  scene.add(lamp);

  var spot = new THREE.SpotLight(0xffe2b4, 11, 80, .42, .5, 1.5);
  spot.position.copy(lampPos);
  spot.target.position.set(25, 0, -4);
  scene.add(spot, spot.target);

  // --- volumetric pass -------------------------------------------------------------------------
  var rt = new THREE.WebGLRenderTarget(W, H, {
    depthTexture: new THREE.DepthTexture(W, H, THREE.UnsignedShortType), depthBuffer: true
  });

  var volMat = new THREE.ShaderMaterial({
    uniforms: {
      tDiffuse: { value: null }, tDepth: { value: null },
      invProjView: { value: new THREE.Matrix4() },
      camPos: { value: new THREE.Vector3() },
      lightPos: { value: new THREE.Vector3() },
      lightDir: { value: new THREE.Vector3(0, -1, 0) },
      lightColor: { value: new THREE.Color(0xffdcaa) },
      cosOuter: { value: Math.cos(.55) }, cosInner: { value: Math.cos(.16) },
      near: { value: .1 }, far: { value: 220 }, time: { value: 0 }
    },
    vertexShader: [
      "varying vec2 vUv;",
      "void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }"
    ].join("\n"),
    fragmentShader: [
      "precision highp float;",
      "varying vec2 vUv;",
      "uniform sampler2D tDiffuse; uniform sampler2D tDepth;",
      "uniform mat4 invProjView; uniform vec3 camPos; uniform vec3 lightPos; uniform vec3 lightDir;",
      "uniform vec3 lightColor; uniform float cosOuter; uniform float cosInner;",
      "uniform float near; uniform float far; uniform float time;",
      "float linearDepth(float d){ float z = d * 2.0 - 1.0;",
      "  return (2.0 * near * far) / (far + near - z * (far - near)); }",
      "void main(){",
      "  vec3 col = texture2D(tDiffuse, vUv).rgb;",
      "  float sceneDist = linearDepth(texture2D(tDepth, vUv).x);",
      "  vec4 wp = invProjView * vec4(vUv * 2.0 - 1.0, 1.0, 1.0);",
      "  vec3 dir = normalize(wp.xyz / wp.w - camPos);",
      "  float maxT = min(sceneDist, 95.0);",
      "  const int STEPS = 40;",
      "  float stepLen = maxT / float(STEPS);",
      "  vec3 acc = vec3(0.0);",
      "  for (int i = 0; i < STEPS; i++) {",
      "    vec3 p = camPos + dir * ((float(i) + 0.5) * stepLen);",
      "    vec3 toLight = lightPos - p;",
      "    float dist = length(toLight);",
      "    vec3 l = toLight / max(dist, 0.001);",
      "    float cone = smoothstep(cosOuter, cosInner, dot(-l, lightDir));",
      "    float flick = 0.85 + 0.15 * sin(time * 1.6 + p.z * 0.4 + p.x * 0.2);",
      "    float atten = cone * flick / (1.0 + 0.02 * dist * dist);",
      "    float g = 0.45;",
      "    float ct = dot(dir, -l);",
      "    float phase = (1.0 - g * g) / (12.566 * pow(1.0 + g * g - 2.0 * g * ct, 1.5));",
      "    acc += lightColor * atten * phase * stepLen;",
      "  }",
      "  gl_FragColor = vec4(col + acc * 0.62, 1.0);",
      "}"
    ].join("\n"),
    depthTest: false, depthWrite: false
  });
  var quadScene = new THREE.Scene();
  quadScene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), volMat));
  var quadCam = new THREE.Camera();

  // --- shots ------------------------------------------------------------------------------------
  // Look targets are deliberately offset from each subject so the subject sits around a third of the
  // way in from one edge. The middle third stays dark: that is where the face and the copy go.
  var SHOTS = [
    { name: "aquarium", pos: [-3.5, 5.4, 9.5], look: [-16.5, 5, 0], fov: 54 },
    { name: "flock", pos: [8.5, 12.5, 14], look: [-2.5, 9.2, -1], fov: 50 },
    { name: "shaft", pos: [9, 8.5, 18], look: [27, 8, -4], fov: 46 },
    { name: "wide", pos: [1, 9.5, 34], look: [-2.5, 6.5, 0], fov: 52 }
  ];
  var SHOT_SECONDS = 7.5;
  var shotIndex = 0, shotStart = 0;

  function applyShot(i) {
    var s = SHOTS[i];
    camera.position.set(s.pos[0], s.pos[1], s.pos[2]);
    camera.lookAt(s.look[0], s.look[1], s.look[2]);
    camera.fov = s.fov;
    camera.updateProjectionMatrix();
  }
  applyShot(0);

  // --- animation ---------------------------------------------------------------------------------
  var tmpM = new THREE.Matrix4(), tmpQ = new THREE.Quaternion(), tmpS = new THREE.Vector3();
  var localCentre = new THREE.Vector3();
  var t0 = performance.now(), last = t0, running = false;

  function frame(now) {
    if (!running) {
      requestAnimationFrame(frame); return;
    }
    var dt = Math.min(.05, (now - last) / 1000);
    last = now;
    var t = (now - t0) / 1000;

    // hard cut, no dissolve: a dissolve between two unrelated places reads as a mistake
    if (t - shotStart > SHOT_SECONDS) {
      shotStart = t;
      shotIndex = (shotIndex + 1) % SHOTS.length;
      applyShot(shotIndex);
    }

    for (var i = 0; i < FISH; i++) {
      var f = fishState[i];
      if (f.p.x > 5.2 || f.p.x < -5.2) f.v.x *= -1;
      if (f.p.y > 3.1 || f.p.y < -3.1) f.v.y *= -1;
      if (f.p.z > 3.1 || f.p.z < -3.1) f.v.z *= -1;
      f.v.x += Math.sin(t * 2.2 + f.ph) * .16 * dt;
      f.v.z += Math.cos(t * 1.8 + f.ph) * .16 * dt;
      f.v.normalize();
      f.p.addScaledVector(f.v, dt * 1.9);
      tmpQ.setFromUnitVectors(new THREE.Vector3(0, 0, 1), f.v);
      tmpS.setScalar(f.s);
      tmpM.compose(f.p, tmpQ, tmpS);
      fish.setMatrixAt(i, tmpM);
    }
    fish.instanceMatrix.needsUpdate = true;

    for (var bi = 0; bi < BUB; bi++) {
      var bd = bubData[bi];
      bd.y += bd.v * dt;
      if (bd.y > 3.5) { bd.y = -3.6; bd.x = rnd(-5.4, 5.4); bd.z = rnd(-3.2, 3.2); }
      bubPos[bi * 3] = bd.x; bubPos[bi * 3 + 1] = bd.y; bubPos[bi * 3 + 2] = bd.z;
    }
    bubbles.geometry.attributes.position.needsUpdate = true;

    flockCentre.set(Math.sin(t * .35) * 3.5, 9 + Math.sin(t * .6) * 1.2, Math.cos(t * .45) * 3.5);
    // spatial locality: neighbours are the next few indices, so the flock is cheap without a grid
    for (var k = 0; k < BIRDS; k++) {
      var b = birdState[k];
      var sx = 0, sy = 0, sz = 0, ax = 0, ay = 0, az = 0, cx = 0, cy = 0, cz = 0, n = 0;
      for (var j = k + 1; j < Math.min(k + 14, BIRDS); j++) {
        var o = birdState[j];
        var dx = o.p.x - b.p.x, dy = o.p.y - b.p.y, dz = o.p.z - b.p.z;
        var d2 = dx * dx + dy * dy + dz * dz;
        if (d2 < 10) { sx -= dx; sy -= dy; sz -= dz; }
        if (d2 < 45) { ax += o.v.x; ay += o.v.y; az += o.v.z; cx += o.p.x; cy += o.p.y; cz += o.p.z; n++; }
      }
      if (n) {
        b.v.x += (ax / n - b.v.x) * 1.2 * dt + (cx / n - b.p.x) * .25 * dt;
        b.v.y += (ay / n - b.v.y) * 1.2 * dt + (cy / n - b.p.y) * .25 * dt;
        b.v.z += (az / n - b.v.z) * 1.2 * dt + (cz / n - b.p.z) * .25 * dt;
      }
      b.v.x += sx * 1.1 * dt + (flockCentre.x - b.p.x) * .3 * dt;
      b.v.y += sy * 1.1 * dt + (flockCentre.y - b.p.y) * .3 * dt;
      b.v.z += sz * 1.1 * dt + (flockCentre.z - b.p.z) * .3 * dt;
      var sp = b.v.length() || 1;
      if (sp > 7) b.v.multiplyScalar(7 / sp);
      b.p.addScaledVector(b.v, dt);
      tmpQ.setFromUnitVectors(new THREE.Vector3(0, 0, 1), b.v.normalize());
      // wing beat, as a scale pulse on the flattened axis
      tmpS.set(1, .55 + Math.abs(Math.sin(t * 7 + k)) * .9, 1);
      tmpM.compose(b.p, tmpQ, tmpS);
      birds.setMatrixAt(k, tmpM);
    }
    birds.instanceMatrix.needsUpdate = true;

    var sway = Math.sin(t * .45) * .1;
    volMat.uniforms.lightDir.value.set(Math.sin(sway) * .35, -1, Math.cos(sway) * .12).normalize();

    renderer.setRenderTarget(rt);
    renderer.render(scene, camera);
    renderer.setRenderTarget(null);

    volMat.uniforms.tDiffuse.value = rt.texture;
    volMat.uniforms.tDepth.value = rt.depthTexture;
    volMat.uniforms.camPos.value.copy(camera.position);
    volMat.uniforms.lightPos.value.copy(lampPos);
    volMat.uniforms.time.value = t;
    volMat.uniforms.invProjView.value
      .copy(new THREE.Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse))
      .invert();

    renderer.autoClear = false;
    renderer.clear();
    renderer.render(quadScene, quadCam);
    renderer.autoClear = true;

    requestAnimationFrame(frame);
  }

  running = true;
  window.addEventListener("resize", function () {
    // the render size never changes: that is the whole point of 640 wide
  });
  requestAnimationFrame(function (n) { t0 = last = n; shotStart = 0; frame(n); });
})();
