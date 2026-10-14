import { Environment, Lightformer, OrbitControls } from '@react-three/drei';
import { Canvas } from '@react-three/fiber';
import { useEffect, useMemo, useRef, useState } from 'react';
import * as THREE from 'three';
import type { BoardShape } from '../lib/composite';
import type { StepModel } from '../lib/step';
import type { Faces } from '../lib/useBoard';

const MAX_GEOMETRY_HOLES = 1200; // beyond this the texture cuts the holes instead (keeps triangulation fast)

function pointInPoly(p: [number, number], poly: [number, number][]): boolean {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, yi] = poly[i]!;
    const [xj, yj] = poly[j]!;
    if (yi > p[1] !== yj > p[1] && p[0] < ((xj - xi) * (p[1] - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

function circlePath(x: number, y: number, r: number): THREE.Path {
  const p = new THREE.Path();
  p.absarc(x, y, r, 0, Math.PI * 2, true);
  return p;
}

function slotPath(x1: number, y1: number, x2: number, y2: number, r: number): THREE.Path {
  const a = Math.atan2(y2 - y1, x2 - x1);
  const p = new THREE.Path();
  p.absarc(x2, y2, r, a - Math.PI / 2, a + Math.PI / 2, true);
  p.absarc(x1, y1, r, a + Math.PI / 2, a + (3 * Math.PI) / 2, true);
  p.closePath();
  return p;
}

export function buildShapes(shape: BoardShape): THREE.Shape[] {
  const outers = shape.loops.filter((l) => l.closed && !l.hole && l.points.length >= 3);
  const shapes = outers.map((l) => new THREE.Shape(l.points.map(([x, y]) => new THREE.Vector2(x, y))));
  const owner = (pt: [number, number]) => outers.findIndex((l) => pointInPoly(pt, l.points));
  for (const l of shape.loops.filter((l) => l.closed && l.hole && l.points.length >= 3)) {
    const i = owner(l.points[0]!);
    if (i >= 0) shapes[i]!.holes.push(new THREE.Path(l.points.map(([x, y]) => new THREE.Vector2(x, y))));
  }
  if (shape.holes.length <= MAX_GEOMETRY_HOLES) {
    for (const h of shape.holes) {
      const [x, y, d] = h as [number, number, number];
      const i = owner([x, y]);
      if (i < 0) continue;
      shapes[i]!.holes.push(h.length === 6 ? slotPath(x, y, h[4]!, h[5]!, d / 2) : circlePath(x, y, d / 2));
    }
  }
  return shapes;
}

function useTexture(canvas: HTMLCanvasElement | null) {
  const tex = useMemo(() => {
    if (!canvas) return null;
    const t = new THREE.CanvasTexture(canvas);
    t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = 16;
    t.needsUpdate = true;
    return t;
  }, [canvas]);
  useEffect(() => () => tex?.dispose(), [tex]);
  return tex;
}

export function Board({ shape, faces, thickness }: { shape: BoardShape; faces: Faces; thickness: number }) {
  const [x0, y0, x1, y1] = shape.box as [number, number, number, number];
  const cx = (x0 + x1) / 2;
  const cy = (y0 + y1) / 2;
  const t = Math.min(3.2, Math.max(0.2, thickness));

  const shapes = useMemo(() => buildShapes(shape), [shape]);
  const body = useMemo(() => {
    const g = new THREE.ExtrudeGeometry(shapes, { depth: t, bevelEnabled: false, curveSegments: 10 });
    g.translate(-cx, -cy, -t / 2);
    return g;
  }, [shapes, t, cx, cy]);
  const face = useMemo(() => {
    const g = new THREE.ShapeGeometry(shapes, 10);
    const pos = g.attributes.position!;
    const uv = new Float32Array(pos.count * 2);
    for (let i = 0; i < pos.count; i++) {
      uv[i * 2] = (pos.getX(i) - x0) / (x1 - x0);
      uv[i * 2 + 1] = (pos.getY(i) - y0) / (y1 - y0);
    }
    g.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
    g.translate(-cx, -cy, 0);
    return g;
  }, [shapes, x0, x1, y0, y1, cx, cy]);

  const topTex = useTexture(faces.top);
  const botTex = useTexture(faces.bottom);
  const diag = Math.hypot(x1 - x0, y1 - y0);
  // The picture sits a hair above the board. On a big board a hair is below what the depth buffer can tell apart, which flickers,
  // so the gap grows with the board and the picture also gets a polygon offset.
  const lift = Math.max(0.03, diag * 0.0006);

  return (
    <group rotation={[-Math.PI / 2, 0, 0]}>
      <mesh geometry={body}>
        <meshStandardMaterial color="#c9b68a" roughness={0.7} />
      </mesh>
      {topTex && (
        <mesh geometry={face} position={[0, 0, t / 2 + lift]}>
          <meshPhysicalMaterial map={topTex} transparent alphaTest={0.02} roughness={0.62} clearcoat={0.1} clearcoatRoughness={0.55} polygonOffset polygonOffsetFactor={-2} polygonOffsetUnits={-2} side={THREE.FrontSide} />
        </mesh>
      )}
      {botTex && (
        <mesh geometry={face} position={[0, 0, -t / 2 - lift]}>
          <meshPhysicalMaterial map={botTex} transparent alphaTest={0.02} roughness={0.62} clearcoat={0.1} clearcoatRoughness={0.55} polygonOffset polygonOffsetFactor={-2} polygonOffsetUnits={-2} side={THREE.BackSide} />
        </mesh>
      )}
    </group>
  );
}


const DEFAULT_PART = '#2b2d31'; // STEP parts that carry no colour: dark plastic, like most component bodies

function materialFor(color: [number, number, number] | null): THREE.MeshStandardMaterial {
  const c = new THREE.Color();
  if (!color) return new THREE.MeshStandardMaterial({ color: DEFAULT_PART, roughness: 0.5, metalness: 0.1 });
  c.setRGB(color[0], color[1], color[2], THREE.SRGBColorSpace);
  const lo = Math.min(...color);
  const hi = Math.max(...color);
  const metal = lo > 0.45 && hi - lo < 0.1; // light grey = pins, shields, connector shells
  return new THREE.MeshStandardMaterial({ color: c, roughness: metal ? 0.32 : 0.55, metalness: metal ? 0.85 : 0.08, side: THREE.DoubleSide });
}

/** The customer's own STEP model: the board with its components, exactly as exported from their CAD tool. */
function StepScene({ model }: { model: StepModel }) {
  const [x0, y0, z0, x1, y1, z1] = model.box;
  // The vertex arrays belong to the cached model, so they are only read here, never moved: the board is centred by a group offset.
  const parts = useMemo(() => model.parts.map((p) => {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(p.position, 3));
    g.setAttribute('normal', new THREE.BufferAttribute(p.normal, 3));
    g.setIndex(new THREE.BufferAttribute(p.index, 1));
    return { geometry: g, material: materialFor(p.color) };
  }), [model]);
  useEffect(() => () => parts.forEach((p) => { p.geometry.dispose(); p.material.dispose(); }), [parts]);
  return (
    <group rotation={[-Math.PI / 2, 0, 0]}>
      <group position={[-(x0 + x1) / 2, -(y0 + y1) / 2, -(z0 + z1) / 2]}>
        {parts.map((p, i) => <mesh key={i} geometry={p.geometry} material={p.material} />)}
      </group>
    </group>
  );
}

/** A second press that follows a first within this time (and distance) turns the drag into a pan. */
const DOUBLE_PRESS_MS = 400;
const DOUBLE_PRESS_PX = 24;

export default function Board3D({ shape, faces, thickness, resetKey, step }: { shape: BoardShape; faces: Faces; thickness: number; resetKey: number; step?: StepModel | null }) {
  const [x0, y0, x1, y1] = shape.box as [number, number, number, number];
  const diag = step ? Math.hypot(step.box[3] - step.box[0], step.box[4] - step.box[1], step.box[5] - step.box[2]) : Math.hypot(x1 - x0, y1 - y0);
  const [auto, setAuto] = useState(true);
  const wrap = useRef<HTMLDivElement>(null);
  const controls = useRef<{ mouseButtons: { LEFT: number } } | null>(null);
  const last = useRef({ t: 0, x: 0, y: 0 });

  // Double-press and hold moves the board (pan); a normal drag rotates it. Right-drag and two fingers also pan.
  useEffect(() => {
    const el = wrap.current;
    if (!el) return;
    const down = (e: PointerEvent) => {
      if (e.button !== 0 || !controls.current) return;
      const dbl = e.timeStamp - last.current.t < DOUBLE_PRESS_MS && Math.hypot(e.clientX - last.current.x, e.clientY - last.current.y) < DOUBLE_PRESS_PX;
      controls.current.mouseButtons.LEFT = dbl ? THREE.MOUSE.PAN : THREE.MOUSE.ROTATE;
      el.style.cursor = dbl ? 'move' : 'grabbing';
      last.current = { t: e.timeStamp, x: e.clientX, y: e.clientY };
    };
    const up = () => {
      el.style.cursor = 'grab';
      last.current.t = performance.now();
    };
    el.addEventListener('pointerdown', down, true); // capture: runs before OrbitControls reads the buttons
    window.addEventListener('pointerup', up);
    return () => {
      el.removeEventListener('pointerdown', down, true);
      window.removeEventListener('pointerup', up);
    };
  }, []);

  return (
    <div ref={wrap} className="absolute inset-0 cursor-grab" onPointerDown={() => setAuto(false)}>
      <Canvas
        key={`${resetKey}-${step ? 'step' : 'fab'}`}
        dpr={[1, 2]}
        gl={{ antialias: true, alpha: true, preserveDrawingBuffer: false }}
        camera={{ position: [0, diag * 1.35, diag * 0.9], fov: 35, near: Math.max(0.5, diag * 0.02), far: diag * 12 }}
        aria-label="3D board"
      >
        <ambientLight intensity={step ? 1.6 : 1.4} />
        <directionalLight position={[diag * 0.6, diag * 1.5, diag]} intensity={step ? 2.2 : 1.7} />
        <directionalLight position={[-diag, -diag * 1.5, -diag * 0.6]} intensity={1.2} />
        {step ? (
          <>
            <StepScene model={step} />
            <Environment resolution={128} environmentIntensity={1.6}>
              <Lightformer form="rect" intensity={3} position={[0, 6, 4]} scale={[12, 6, 1]} />
              <Lightformer form="rect" intensity={1.6} position={[-6, 2, -4]} rotation-y={Math.PI / 2} scale={[8, 4, 1]} />
              <Lightformer form="rect" intensity={1.2} position={[6, 1, 2]} rotation-y={-Math.PI / 2} scale={[8, 4, 1]} />
            </Environment>
          </>
        ) : (
          <Board shape={shape} faces={faces} thickness={thickness} />
        )}
        <OrbitControls
          ref={controls as never}
          makeDefault
          enablePan
          screenSpacePanning
          zoomToCursor
          enableDamping
          dampingFactor={0.12}
          panSpeed={1.2}
          minDistance={diag * 0.15}
          maxDistance={diag * 5}
          autoRotate={auto}
          autoRotateSpeed={1.4}
        />
      </Canvas>
    </div>
  );
}
