import type { Release } from "../../lib/data/releases";
import {
  checkedJson,
  nativeRoot,
  supplement,
} from "../../lib/data/release-assets";
import type { CustomLayerInterface, Map as MapView } from "maplibre-gl";
import type { FeatureCollection, Polygon } from "geojson";
import { pixel, lngLat, type Grid } from "./spatial";

export type Band = "velocity" | "uncertainty" | "temporalCoherence" | "mask";
type DisplayGrid = Pick<
  Grid,
  "x" | "y" | "step" | "epsg" | "width" | "height"
> & {
  texture: [number, number];
  bands: Record<Band, string>;
};
async function fetchBytes(
  name: string,
  hash: string,
  signal: AbortSignal,
  compressed = false,
) {
  // Bands already carry their digest in the filename. Version mutable manifests too.
  const response = await fetch(compressed ? name : name + "?sha256=" + hash, {
    signal,
    cache: "force-cache",
  });
  if (!response.ok || !response.body) throw Error("Missing display band");
  const data = compressed
    ? await new Response(
        response.body.pipeThrough(new DecompressionStream("gzip")),
      ).arrayBuffer()
    : await response.arrayBuffer();
  const digest = await crypto.subtle.digest("SHA-256", data);
  if (
    Array.from(new Uint8Array(digest), (n) =>
      n.toString(16).padStart(2, "0"),
    ).join("") !== hash
  )
    throw Error("Display checksum mismatch");
  return new Uint8Array(data);
}

// The published polygons are native pixel boundaries rounded to six decimal
// places in WGS84. Recover only unambiguous grid edges for the GL line layer.
// Neither the archived features nor the measurement/GeoJSON exports change.
export function displayOutlines(
  grid: DisplayGrid,
  collection: FeatureCollection<Polygon>,
) {
  for (const feature of collection.features) {
    feature.geometry.coordinates = feature.geometry.coordinates.map((ring) => {
      const corners = ring.map((p) => pixel(grid, p));
      if (
        corners.some((p) => p.some((v) => Math.abs(Math.round(v) - v) > 0.002))
      )
        return ring;
      const result: number[][] = [];
      for (let i = 0; i < corners.length; i++) {
        const [x, y] = corners[i].map(Math.round);
        const [a, b] = (corners[i + 1] ?? corners[i]).map(Math.round);
        const n = Math.max(
          1,
          Math.ceil(
            Math.max(Math.abs(a - x), Math.abs(b - y)) / meshStride(grid),
          ),
        );
        for (let j = 0; j < n; j++)
          result.push(
            lngLat(grid, x + ((a - x) * j) / n, y + ((b - y) * j) / n),
          );
      }
      return result;
    });
  }
  return collection;
}

// Use pixel edges (not centres) and one continuous mesh across all sparse tiles.
// Split Mercator coordinates before conversion to floats. Subtract the camera
// origin first so a float32 world coordinate cannot snap at high zoom.
// Normalized Web Mercator for the flat map. Keep the grid transform usable
// without loading MapLibre's browser bundle in Node test discovery.
function mercator([lon, lat]: number[]) {
  return {
    x: (180 + lon) / 360,
    y:
      (180 -
        (180 / Math.PI) *
          Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360))) /
      360,
  };
}
const split = 65536;
// Maintain PR #59's maximum chord length for coarser grids.
function meshStride(grid: DisplayGrid) {
  return Math.max(1, Math.min(12, Math.floor(465 / grid.step)));
}

export function mesh(grid: DisplayGrid) {
  const stride = meshStride(grid);
  const cols = Math.ceil(grid.width / stride),
    rows = Math.ceil(grid.height / stride);
  const vertices = new Float32Array((rows + 1) * (cols + 1) * 6);

  const Element = vertices.length / 6 > 65535 ? Uint32Array : Uint16Array;
  for (let y = 0; y <= rows; y++)
    for (let x = 0; x <= cols; x++) {
      const col = Math.min(x * stride, grid.width),
        row = Math.min(y * stride, grid.height);
      const p = mercator(lngLat(grid, col, row));
      const u = p.x * split,
        v = p.y * split;
      const i = y * (cols + 1) + x;
      vertices.set(
        [Math.floor(u), Math.floor(v), u % 1, v % 1, col, row],
        6 * i,
      );
    }
  // All detail levels address the same vertices and texture, without tile
  // swaps or per-frame uploads. Only projection tessellation changes.
  function elements(skip: number) {
    const indices = new Element(
      Math.ceil(cols / skip) * Math.ceil(rows / skip) * 6,
    );
    let k = 0;
    for (let y = 0; y < rows; y += skip)
      for (let x = 0; x < cols; x += skip) {
        const a = y * (cols + 1) + x,
          b = Math.min(y + skip, rows) * (cols + 1) + x,
          dx = Math.min(skip, cols - x);
        indices.set([a, b, a + dx, a + dx, b, b + dx], k);
        k += 6;
      }
    return indices;
  }
  return {
    vertices,
    indices: elements(1),
    medium: elements(3),
    overview: elements(8),
  };
}
const vertex = `#version 300 es
layout(location=0) in vec4 mercator;
layout(location=1) in vec2 edge;
uniform mat3 camera;
uniform vec4 origin;
out vec2 pixel;
void main(){
 vec2 delta=(mercator.xy-origin.xy)+(mercator.zw-origin.zw);
 vec3 clip=camera*vec3(delta,1.);
 gl_Position=vec4(clip.xy,0.,clip.z);
 pixel=edge;
}`;
const fragment = `#version 300 es
precision highp float;
in vec2 pixel;
uniform sampler2D band;
uniform float opacity;
out vec4 color;
// Fractional area at a native cell edge, constant class colour inside it.
vec4 footprint(vec2 p, vec2 width, vec2 size, float lod){
 vec2 boundary=floor(p+.5);
 vec2 coord=boundary+clamp((p-boundary)/min(width,vec2(1.)),vec2(-.5),vec2(.5));
 return textureLod(band,coord/size,lod);
}
void main(){
 vec2 span=max(fwidth(pixel),vec2(0.00001));
 vec2 size=vec2(textureSize(band,0));
 float width=max(span.x,span.y);
 if(width<=1.){
   color=footprint(pixel,span,size,0.)*opacity;
 }else{
   // Integrate four sub-footprints. Coarser overviews use the mip pyramid
   // of premultiplied colours, so transparent cells never add signal.
   float lod=max(0.,log2(width)-1.);
   vec2 d=span*.25;
   vec2 r=vec2(d.x,-d.y);
   color=(footprint(pixel-d,span*.5,size,lod)+footprint(pixel+d,span*.5,size,lod)
        +footprint(pixel-r,span*.5,size,lod)+footprint(pixel+r,span*.5,size,lod))*(.25*opacity);
 }
}`;

function resources(gl: WebGL2RenderingContext, grid: DisplayGrid) {
  const program = gl.createProgram()!;
  for (const [kind, source] of [
    [gl.VERTEX_SHADER, vertex],
    [gl.FRAGMENT_SHADER, fragment],
  ] as const) {
    const shader = gl.createShader(kind)!;
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
    gl.deleteShader(shader);
  }
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
    gl.deleteProgram(program);
    throw Error("Display shader unavailable");
  }
  const vao = gl.createVertexArray(),
    vbo = gl.createBuffer(),
    ibo = gl.createBuffer();
  const texture = gl.createTexture();
  const { vertices, indices, medium, overview } = mesh(grid);
  gl.bindVertexArray(vao);
  gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
  gl.bufferData(gl.ARRAY_BUFFER, vertices, gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0);
  gl.vertexAttribPointer(0, 4, gl.FLOAT, false, 24, 0);
  gl.enableVertexAttribArray(1);
  gl.vertexAttribPointer(1, 2, gl.FLOAT, false, 24, 16);
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ibo);
  const mid = indices.byteLength,
    far = mid + medium.byteLength;
  gl.bufferData(
    gl.ELEMENT_ARRAY_BUFFER,
    far + overview.byteLength,
    gl.STATIC_DRAW,
  );
  gl.bufferSubData(gl.ELEMENT_ARRAY_BUFFER, 0, indices);
  gl.bufferSubData(gl.ELEMENT_ARRAY_BUFFER, mid, medium);
  gl.bufferSubData(gl.ELEMENT_ARRAY_BUFFER, far, overview);
  gl.bindVertexArray(null);
  const camera = gl.getUniformLocation(program, "camera");
  const origin = gl.getUniformLocation(program, "origin");
  const alpha = gl.getUniformLocation(program, "opacity");
  const fineCount = indices.length,
    midCount = medium.length,
    farCount = overview.length;
  return {
    draw(
      map: MapView,
      m: ArrayLike<number>,
      opacity: number,
      bytes?: Uint8Array<ArrayBuffer>,
    ) {
      const center = mercator(map.getCenter().toArray());
      const x = center.x * split,
        y = center.y * split;
      gl.useProgram(program);
      gl.uniform4f(origin, Math.floor(x), Math.floor(y), x % 1, y % 1);
      gl.uniformMatrix3fv(camera, false, [
        m[0] / split,
        m[1] / split,
        m[3] / split,
        m[4] / split,
        m[5] / split,
        m[7] / split,
        m[0] * center.x + m[4] * center.y + m[12],
        m[1] * center.x + m[5] * center.y + m[13],
        m[3] * center.x + m[7] * center.y + m[15],
      ]);
      gl.uniform1f(alpha, opacity);
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, texture);
      if (bytes) {
        const t = gl.TEXTURE_2D;
        gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
        gl.texParameteri(t, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
        gl.texParameteri(t, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        gl.texParameteri(t, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
        gl.texParameteri(t, gl.TEXTURE_MAG_FILTER, gl.LINEAR);

        gl.texImage2D(
          t,
          0,
          gl.RGBA8,
          ...grid.texture,
          0,
          gl.RGBA,
          gl.UNSIGNED_BYTE,
          bytes,
        );
        gl.generateMipmap(t);
      }
      gl.bindVertexArray(vao);
      const zoom = map.getZoom();
      const count = zoom <= 14 ? farCount : zoom <= 18 ? midCount : fineCount;
      const offset = zoom <= 14 ? far : zoom <= 18 ? mid : 0;
      gl.drawElements(
        gl.TRIANGLES,
        count,
        indices.BYTES_PER_ELEMENT === 2 ? gl.UNSIGNED_SHORT : gl.UNSIGNED_INT,
        offset,
      );
      gl.bindVertexArray(null);
      gl.bindTexture(gl.TEXTURE_2D, null);
    },
    dispose() {
      gl.deleteVertexArray(vao);
      gl.deleteBuffer(vbo);
      gl.deleteBuffer(ibo);
      gl.deleteTexture(texture);
      gl.deleteProgram(program);
    },
  };
}

export function displayLayer(map: MapView, fail: () => void, release: Release) {
  const root = nativeRoot(release);
  const lifetime = new AbortController();
  let manifest: Promise<DisplayGrid> | undefined;
  const getManifest = () =>
    (manifest ??= fetchBytes(
      root + "display.json",
      release.displayHash,
      lifetime.signal,
    )
      .then(
        (bytes) => JSON.parse(new TextDecoder().decode(bytes)) as DisplayGrid,
      )
      .catch((error) => {
        manifest = undefined;
        throw error;
      }));
  async function outlines(url: string) {
    try {
      const [g, response] = await Promise.all([
        getManifest(),
        fetch(url, { signal: lifetime.signal }),
      ]);
      if (!response.ok) throw Error("Missing hotspots");
      const collection = displayOutlines(
        g,
        await checkedJson(
          response,
          supplement(release, "hotspots.geojson")?.sha256,
        ),
      );
      if (!lifetime.signal.aborted)
        map
          .getSource<import("maplibre-gl").GeoJSONSource>("b0-hotspots")
          ?.setData(collection);
    } catch {
      if (!lifetime.signal.aborted) fail();
    }
  }
  let grid: DisplayGrid | undefined;
  let pending: Uint8Array<ArrayBuffer> | undefined;
  let gpu: ReturnType<typeof resources> | undefined;
  let request: AbortController | undefined;
  let current: Band | null = null;
  let opacity = 0,
    ready = false;
  async function select(band: Band | null, value: number) {
    opacity = value;
    map.triggerRepaint();
    if (current === band) return;
    current = band;
    request?.abort();
    pending = undefined;
    ready = false;
    if (!band) return;
    request = new AbortController();
    const signal = request.signal;
    try {
      grid ??= await getManifest();
      if (signal.aborted) return;
      const hash = grid.bands[band];
      const data = await fetchBytes(root + hash + ".rgba", hash, signal, true);
      if (signal.aborted) return;
      pending = data;
      map.triggerRepaint();
    } catch {
      if (!signal.aborted) {
        current = null;
        fail();
      }
    }
  }
  const layer: CustomLayerInterface = {
    id: "b0-native",
    type: "custom",
    render(context, { defaultProjectionData }) {
      if (!grid || (!pending && !ready) || opacity === 0) return;
      try {
        gpu ??= resources(context as WebGL2RenderingContext, grid);
        gpu.draw(map, defaultProjectionData.mainMatrix, opacity, pending);
        pending = undefined;
        ready = true;
      } catch {
        ready = false;
        pending = undefined;
        fail();
      }
    },
    onRemove() {
      lifetime.abort();
      request?.abort();
      gpu?.dispose();
      gpu = undefined;
    },
  };
  return { layer, select, outlines };
}
