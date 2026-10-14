import { OrbitControls } from '@react-three/drei';
import { Canvas, useFrame } from '@react-three/fiber';
import { useRef } from 'react';
import type * as THREE from 'three';
import type { ShowcaseBoard } from '../lib/showcase';
import type { Faces } from '../lib/useBoard';
import { Board } from './Board3D';

/** The board floats (a slow bob) and grows in when it changes. */
function Floating({ board, faces, still }: { board: ShowcaseBoard; faces: Faces; still: boolean }) {
  const g = useRef<THREE.Group>(null);
  const born = useRef(performance.now());
  const [x0, y0, x1, y1] = board.shape.box as [number, number, number, number];
  const diag = Math.hypot(x1 - x0, y1 - y0);
  useFrame(({ clock }) => {
    const grow = Math.min(1, (performance.now() - born.current) / 700);
    const ease = 1 - Math.pow(1 - grow, 3);
    if (g.current) {
      g.current.scale.setScalar(0.82 + 0.18 * ease);
      g.current.position.y = still ? 0 : Math.sin(clock.elapsedTime * 0.9) * diag * 0.018;
    }
  });
  return (
    <group ref={g}>
      <Board shape={board.shape} faces={faces} thickness={board.thickness} />
    </group>
  );
}

/** Real sample boards, drawn in 3D from their own Gerber files, turning slowly. Drag to turn it yourself. */
export default function ShowcaseScene({ board, faces, still }: { board: ShowcaseBoard; faces: Faces; still: boolean }) {
  const [x0, y0, x1, y1] = board.shape.box as [number, number, number, number];
  const diag = Math.hypot(x1 - x0, y1 - y0);
  return (
    <Canvas key={board.id} dpr={[1, 2]} gl={{ antialias: true, alpha: true }} camera={{ position: [0, diag * 1.3, diag * 1.3], fov: 30, near: Math.max(0.5, diag * 0.02), far: diag * 12 }} aria-label={board.name}>
      <ambientLight intensity={1.5} />
      <directionalLight position={[diag * 0.6, diag * 1.5, diag]} intensity={1.8} />
      <directionalLight position={[-diag, -diag * 1.5, -diag * 0.6]} intensity={1.3} />
      <Floating key={board.id} board={board} faces={faces} still={still} />
      <OrbitControls enableZoom={false} enablePan={false} enableDamping dampingFactor={0.12} autoRotate={!still} autoRotateSpeed={1.6} minPolarAngle={0.35} maxPolarAngle={1.45} />
    </Canvas>
  );
}
