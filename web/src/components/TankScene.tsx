import { OrbitControls } from '@react-three/drei'
import { Canvas } from '@react-three/fiber'
import { useMemo } from 'react'
import * as THREE from 'three'
import type { StandingWaveSlice } from '../types'

interface TankSceneProps {
  slice: StandingWaveSlice
  field: 'pressure' | 'motion'
  length: number
  width: number
  depth: number
}

function FieldSlice({
  slice,
  field,
  length,
  width,
}: Pick<TankSceneProps, 'slice' | 'field' | 'length' | 'width'>) {
  const geometry = useMemo(() => {
    const rows = slice.y_m.length
    const columns = slice.x_m.length
    const values = field === 'pressure' ? slice.pressure_norm : slice.particle_motion_norm
    const positions = new Float32Array(rows * columns * 3)
    const colors = new Float32Array(rows * columns * 3)
    const indices: number[] = []
    const dark = new THREE.Color('#0b1928')
    const cyan = new THREE.Color('#22d3ee')
    const amber = new THREE.Color('#f59e0b')

    for (let row = 0; row < rows; row += 1) {
      for (let column = 0; column < columns; column += 1) {
        const index = row * columns + column
        const value = values[row]?.[column] ?? 0
        positions[index * 3] = (slice.x_m[column] ?? 0) - length / 2
        positions[index * 3 + 1] = (slice.y_m[row] ?? 0) - width / 2
        positions[index * 3 + 2] = 0
        const color = dark.clone().lerp(field === 'pressure' ? cyan : amber, Math.abs(value))
        if (field === 'pressure' && value < 0) color.lerp(new THREE.Color('#173b56'), 0.7)
        colors[index * 3] = color.r
        colors[index * 3 + 1] = color.g
        colors[index * 3 + 2] = color.b

        if (row < rows - 1 && column < columns - 1) {
          const nextRow = index + columns
          indices.push(index, nextRow, index + 1, index + 1, nextRow, nextRow + 1)
        }
      }
    }

    const mesh = new THREE.BufferGeometry()
    mesh.setAttribute('position', new THREE.BufferAttribute(positions, 3))
    mesh.setAttribute('color', new THREE.BufferAttribute(colors, 3))
    mesh.setIndex(indices)
    mesh.computeVertexNormals()
    return mesh
  }, [field, length, slice, width])

  return (
    <mesh geometry={geometry} position={[0, 0, slice.z_m]}>
      <meshStandardMaterial
        vertexColors
        side={THREE.DoubleSide}
        transparent
        opacity={0.92}
        roughness={0.56}
      />
    </mesh>
  )
}

function TankWireframe({ length, width, depth }: Pick<TankSceneProps, 'length' | 'width' | 'depth'>) {
  const edges = useMemo(
    () => new THREE.EdgesGeometry(new THREE.BoxGeometry(length, width, depth)),
    [depth, length, width],
  )

  return (
    <lineSegments geometry={edges} position={[0, 0, depth / 2]}>
      <lineBasicMaterial color="#385167" transparent opacity={0.9} />
    </lineSegments>
  )
}

export function TankScene({ slice, field, length, width, depth }: TankSceneProps) {
  return (
    <div className="tank-canvas" role="img" aria-label="Interactive 3D tank mode field">
      <Canvas
        camera={{ position: [length * 1.7, -width * 2, depth * 1.5], up: [0, 0, 1], fov: 40 }}
        dpr={[1, 1.5]}
        gl={{ antialias: true, alpha: true }}
      >
        <ambientLight intensity={1.4} />
        <directionalLight position={[2, -3, 5]} intensity={1.8} />
        <TankWireframe length={length} width={width} depth={depth} />
        <FieldSlice slice={slice} field={field} length={length} width={width} />
        <gridHelper
          args={[Math.max(length, width) * 1.5, 12, '#203346', '#132536']}
          rotation={[Math.PI / 2, 0, 0]}
          position={[0, 0, -0.015]}
        />
        <OrbitControls makeDefault enableDamping minDistance={0.8} maxDistance={10} />
      </Canvas>
      <span className="canvas-axis canvas-axis-x">X · m</span>
      <span className="canvas-axis canvas-axis-z">Z · m</span>
    </div>
  )
}
