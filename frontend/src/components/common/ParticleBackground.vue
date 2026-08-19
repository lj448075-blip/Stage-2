<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref } from "vue";
import * as THREE from "three";

const containerRef = ref<HTMLDivElement | null>(null);

let cleanup: (() => void) | null = null;

onMounted(() => {
  if (!containerRef.value) return;

  const container = containerRef.value;

  const CONFIG = {
    effect: "default",
    effectMode: 0,
    particleSize: 179,
    particleCount: 80000,
    shape: "default",
    interactionMode: "auto",
    manualControlTarget: "camera",
    canvasColor: "#000000",
    particleColorMode: "custom",
    customParticleColor: "#f352ff",
  };

  const PARTICLE_COUNT = CONFIG.particleCount;
  let particleSize = CONFIG.particleSize;
  let sceneData: any = null;
  let currentEffect = CONFIG.effect;
  let interactionMode = CONFIG.interactionMode;
  let manualControlTarget = CONFIG.manualControlTarget;
  let effectIntensity = 0;
  let targetEffectIntensity = 0;
  let explosionTriggered = false;
  let explosionTime = 0;

  const cameraControlState = {
    target: null as THREE.Vector3 | null,
    yaw: 0,
    pitch: 0,
    distance: 45,
    minDistance: 20,
    maxDistance: 100,
    isLeftDragging: false,
    isRightDragging: false,
    previousX: 0,
    previousY: 0,
  };

  const mouseState = { isDragging: false, previousX: 0, previousY: 0 };

  const vertexShader = `
    uniform float uTime;
    uniform float uMorph;
    uniform float uPointSize;
    uniform int uEffectMode;
    uniform float uEffectIntensity;
    uniform float uExplosionTime;
    uniform float uCanvasLightness;
    uniform float uParticleColorMode;
    uniform vec3 uCustomParticleColor;
    attribute vec3 targetPosition;
    attribute vec3 targetColor;
    attribute vec3 color;
    attribute vec3 randomOffset;
    varying vec3 vColor;
    varying float vDistance;
    vec3 mod289(vec3 x) { return x - floor(x * (1.0 / 289.0)) * 289.0; }
    vec2 mod289(vec2 x) { return x - floor(x * (1.0 / 289.0)) * 289.0; }
    vec3 permute(vec3 x) { return mod289(((x * 34.0) + 1.0) * x); }
    float snoise(vec2 v) {
      const vec4 C = vec4(0.211324865405187, 0.366025403784439, -0.577350269189626, 0.024390243902439);
      vec2 i = floor(v + dot(v, C.yy));
      vec2 x0 = v - i + dot(i, C.xx);
      vec2 i1 = (x0.x > x0.y) ? vec2(1.0, 0.0) : vec2(0.0, 1.0);
      vec4 x12 = x0.xyxy + C.xxzz;
      x12.xy -= i1;
      i = mod289(i);
      vec3 p = permute(permute(i.y + vec3(0.0, i1.y, 1.0)) + i.x + vec3(0.0, i1.x, 1.0));
      vec3 m = max(0.5 - vec3(dot(x0, x0), dot(x12.xy, x12.xy), dot(x12.zw, x12.zw)), 0.0);
      m = m * m; m = m * m;
      vec3 x = 2.0 * fract(p * C.www) - 1.0;
      vec3 h = abs(x) - 0.5;
      vec3 ox = floor(x + 0.5);
      vec3 a0 = x - ox;
      m *= 1.79284291400159 - 0.85373472095314 * (a0 * a0 + h * h);
      vec3 g;
      g.x = a0.x * x0.x + h.x * x0.y;
      g.yz = a0.yz * x12.xz + h.yz * x12.yw;
      return 130.0 * dot(m, g);
    }
    void main() {
      vec3 mixedBase = mix(color, targetColor, uMorph);
      vColor = mix(mixedBase, uCustomParticleColor, uParticleColorMode);
      vec3 pos = mix(position, targetPosition, uMorph);
      vec3 originalPos = pos;
      float effectMix = uEffectIntensity;
      if (uEffectMode == 0) {
        float noise = sin(uTime * 1.5 + position.x * 0.3) * cos(uTime * 1.5 + position.y * 0.3);
        pos += normalize(pos) * noise * (0.2 * (1.0 - uMorph));
        pos.x += sin(uTime * 0.3 + position.z) * 0.1;
        pos.y += cos(uTime * 0.3 + position.x) * 0.1;
      } else if (uEffectMode == 1) {
        vec3 scatterDir = normalize(pos + randomOffset * 0.1);
        pos += scatterDir * effectMix * 8.0;
        pos += sin(uTime + pos.x) * 0.05;
      } else if (uEffectMode == 2) {
        float t = uExplosionTime;
        vec3 dir = normalize(pos + randomOffset * 0.01);
        float dist = length(pos) * 0.1;
        pos += dir * effectMix * 15.0 * (1.0 - exp(-t * 2.0)) * (1.0 + dist);
      } else if (uEffectMode == 3) {
        float angle = atan(pos.x, pos.z);
        float radius = length(pos.xz);
        angle += uTime * 0.5 * (0.5 + effectMix) + effectMix * 2.0;
        pos.x = sin(angle) * radius;
        pos.z = cos(angle) * radius;
        pos.y += sin(uTime + pos.y) * 0.2 * (0.3 + effectMix);
      } else if (uEffectMode == 4) {
        float pulse = sin(uTime * 2.0 + length(pos) * 0.3);
        pos += normalize(pos) * pulse * effectMix * 1.5;
      } else if (uEffectMode == 5) {
        float wave = sin(uTime + pos.y * 0.4) * 0.5 + sin(uTime * 0.5 + pos.x * 0.3) * 0.3;
        pos.y += wave * (0.5 + effectMix);
        pos.x += sin(uTime * 0.8 + pos.z * 0.2) * (0.3 + effectMix * 0.5);
      }
      pos += randomOffset * effectMix * (0.3 + sin(uTime + position.x) * 0.2);
      vDistance = length(pos);
      vec4 mvPosition = modelViewMatrix * vec4(pos, 1.0);
      gl_PointSize = uPointSize * (1.0 / -mvPosition.z);
      gl_PointSize = max(1.0, gl_PointSize * (300.0 / 100.0));
      gl_Position = projectionMatrix * mvPosition;
    }
  `;

  const fragmentShader = `
    uniform float uTime;
    uniform float uCanvasLightness;
    varying vec3 vColor;
    varying float vDistance;
    void main() {
      float dist = distance(gl_PointCoord, vec2(0.5));
      if (dist > 0.5) discard;
      float strength = pow(1.0 - dist * 2.0, 1.6);
      vec3 finalColor = vColor * 2.0;
      float particleLightness = dot(vColor, vec3(0.299, 0.587, 0.114));
      float lightParticle = smoothstep(0.55, 0.95, particleLightness);
      finalColor = mix(finalColor, vColor * 0.45, uCanvasLightness * lightParticle);
      float alpha = strength * (0.8 + sin(vDistance * 0.3 + uTime) * 0.2);
      alpha = mix(alpha, min(alpha * 1.35, 1.0), uCanvasLightness);
      gl_FragColor = vec4(finalColor, alpha);
    }
  `;

  function perceptualLuminanceFromHex(colorValue: string) {
    const c = new THREE.Color(colorValue);
    return 0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b;
  }

  function resolvePointsBlending(canvasBgHex: string, mode: string, particleCustomHex: string) {
    if (perceptualLuminanceFromHex(canvasBgHex) >= 0.58) return THREE.NormalBlending;
    if (mode === "custom" && perceptualLuminanceFromHex(particleCustomHex) < 0.45) return THREE.NormalBlending;
    return THREE.AdditiveBlending;
  }

  function updateCameraFromState(camera: THREE.PerspectiveCamera) {
    if (!cameraControlState.target) return;
    const cp = Math.cos(cameraControlState.pitch);
    const sp = Math.sin(cameraControlState.pitch);
    const cy = Math.cos(cameraControlState.yaw);
    const sy = Math.sin(cameraControlState.yaw);
    camera.position.set(
      cameraControlState.target.x + cameraControlState.distance * sy * cp,
      cameraControlState.target.y + cameraControlState.distance * sp,
      cameraControlState.target.z + cameraControlState.distance * cy * cp,
    );
    camera.lookAt(cameraControlState.target);
  }

  const width = window.innerWidth;
  const height = window.innerHeight;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(35, width / height, 0.1, 1000);
  camera.position.z = 45;
  cameraControlState.target = new THREE.Vector3(0, 0, 0);
  updateCameraFromState(camera);

  const renderer = new THREE.WebGLRenderer({
    antialias: true,
    alpha: true,
    powerPreference: "high-performance",
  });
  renderer.setSize(width, height);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setClearColor(new THREE.Color(CONFIG.canvasColor), 1);
  container.style.backgroundColor = CONFIG.canvasColor;
  // 让 canvas 不拦截表单的鼠标/键盘事件
  renderer.domElement.style.pointerEvents = "none";
  container.appendChild(renderer.domElement);

  const geometry = new THREE.BufferGeometry();
  const positions = new Float32Array(PARTICLE_COUNT * 3);
  const targetPositions = new Float32Array(PARTICLE_COUNT * 3);
  const colors = new Float32Array(PARTICLE_COUNT * 3);
  const targetColors = new Float32Array(PARTICLE_COUNT * 3);
  const randomOffsets = new Float32Array(PARTICLE_COUNT * 3);
  const greenColor = new THREE.Color(0x00ff66);
  const brightWhite = new THREE.Color(0xffffff);

  for (let i = 0; i < PARTICLE_COUNT; i++) {
    const i3 = i * 3;
    const t = (Math.random() - 0.5) * 5.0;
    const angle = Math.random() * Math.PI * 2;
    const radiusBase = 0.4 + Math.pow(Math.abs(t), 2.4);
    const radius = radiusBase * (0.75 + Math.random() * 0.55);
    const x = radius * Math.cos(angle) * 2.9;
    const z = radius * Math.sin(angle) * 2.9;
    const y = t * 7.5;
    positions[i3] = x;
    positions[i3 + 1] = y;
    positions[i3 + 2] = z;
    targetPositions[i3] = x;
    targetPositions[i3 + 1] = y;
    targetPositions[i3 + 2] = z;
    randomOffsets[i3] = (Math.random() - 0.5) * 2;
    randomOffsets[i3 + 1] = (Math.random() - 0.5) * 2;
    randomOffsets[i3 + 2] = (Math.random() - 0.5) * 2;
    const c = Math.random() > 0.7 ? greenColor : brightWhite;
    colors[i3] = c.r;
    colors[i3 + 1] = c.g;
    colors[i3 + 2] = c.b;
    targetColors[i3] = c.r;
    targetColors[i3 + 1] = c.g;
    targetColors[i3 + 2] = c.b;
  }

  geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  geometry.setAttribute("targetPosition", new THREE.BufferAttribute(targetPositions, 3));
  geometry.setAttribute("color", new THREE.BufferAttribute(colors, 3));
  geometry.setAttribute("targetColor", new THREE.BufferAttribute(targetColors, 3));
  geometry.setAttribute("randomOffset", new THREE.BufferAttribute(randomOffsets, 3));

  const customParticleColor = new THREE.Color(CONFIG.customParticleColor);
  const material = new THREE.ShaderMaterial({
    vertexShader,
    fragmentShader,
    transparent: true,
    uniforms: {
      uTime: { value: 0 },
      uMorph: { value: 0 },
      uPointSize: { value: particleSize },
      uEffectMode: { value: CONFIG.effectMode },
      uEffectIntensity: { value: 0 },
      uExplosionTime: { value: 0 },
      uCanvasLightness: { value: perceptualLuminanceFromHex(CONFIG.canvasColor) },
      uParticleColorMode: { value: CONFIG.particleColorMode === "custom" ? 1 : 0 },
      uCustomParticleColor: {
        value: new THREE.Vector3(customParticleColor.r, customParticleColor.g, customParticleColor.b),
      },
    },
    depthWrite: false,
    blending: resolvePointsBlending(CONFIG.canvasColor, CONFIG.particleColorMode, CONFIG.customParticleColor),
  });

  const points = new THREE.Points(geometry, material);
  scene.add(points);
  sceneData = { scene, camera, renderer, points, geometry, material };

  let time = 0;
  let morphFactor = 0;
  const effectModes: Record<string, number> = {
    default: 0,
    scatter: 1,
    explode: 2,
    vortex: 3,
    pulse: 4,
    wave: 5,
  };
  let rafId = 0;
  let isDisposed = false;

  function animate() {
    if (isDisposed) return;
    rafId = requestAnimationFrame(animate);
    time += 0.008;
    if (!sceneData) return;
    const { renderer: r, scene: s, camera: c, points: p, material: m } = sceneData;
    if (interactionMode === "manual") {
      if (manualControlTarget === "camera") {
        updateCameraFromState(c);
      }
    } else {
      let rotationSpeed = 0.0025;
      if (currentEffect === "vortex") rotationSpeed = 0.008 * (0.5 + effectIntensity);
      else if (currentEffect === "explode" && explosionTriggered) rotationSpeed = 0.001;
      p.rotation.y += rotationSpeed;
      p.rotation.z += 0.001;
      p.rotation.x = Math.sin(time * 0.15) * 0.12;
    }
    m.uniforms.uTime.value = time;
    morphFactor += (0 - morphFactor) * 0.05;
    m.uniforms.uMorph.value = morphFactor;
    effectIntensity += (targetEffectIntensity - effectIntensity) * 0.08;
    m.uniforms.uEffectIntensity.value = effectIntensity;
    m.uniforms.uEffectMode.value = effectModes[currentEffect] || 0;
    if (explosionTriggered) {
      explosionTime += 0.016;
      if (explosionTime > 2.0) explosionTime = 0;
    }
    m.uniforms.uExplosionTime.value = explosionTime;
    r.render(s, c);
  }
  animate();

  const handleResize = () => {
    if (!sceneData) return;
    sceneData.camera.aspect = window.innerWidth / window.innerHeight;
    sceneData.camera.updateProjectionMatrix();
    sceneData.renderer.setSize(window.innerWidth, window.innerHeight);
  };
  window.addEventListener("resize", handleResize);

  cleanup = () => {
    isDisposed = true;
    cancelAnimationFrame(rafId);
    window.removeEventListener("resize", handleResize);
    geometry.dispose();
    material.dispose();
    renderer.dispose();
    if (renderer.domElement.parentNode) {
      renderer.domElement.parentNode.removeChild(renderer.domElement);
    }
  };
});

onBeforeUnmount(() => {
  if (cleanup) cleanup();
});
</script>

<template>
  <div ref="containerRef" class="particle-bg-container" aria-hidden="true"></div>
</template>

<style scoped>
.particle-bg-container {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  z-index: 0;
  pointer-events: none;
  overflow: hidden;
}
</style>
