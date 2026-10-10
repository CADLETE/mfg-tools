declare module 'occt-import-js' {
  export interface OcctFace { first: number; last: number; color: [number, number, number] | null }
  export interface OcctMesh {
    name: string;
    color?: [number, number, number];
    attributes: { position: { array: ArrayLike<number> }; normal?: { array: ArrayLike<number> } };
    index: { array: ArrayLike<number> };
    brep_faces?: OcctFace[];
  }
  export interface OcctResult { success: boolean; meshes: OcctMesh[] }
  export interface OcctParams {
    linearUnit?: 'millimeter' | 'centimeter' | 'meter' | 'inch' | 'foot';
    linearDeflectionType?: 'bounding_box_ratio' | 'absolute_value';
    linearDeflection?: number;
    angularDeflection?: number;
  }
  export interface Occt { ReadStepFile(content: Uint8Array, params: OcctParams | null): OcctResult }
  export default function occtimportjs(opts?: { locateFile?: (name: string) => string }): Promise<Occt>;
}
declare module 'occt-import-js/dist/occt-import-js.wasm?url' {
  const url: string;
  export default url;
}
