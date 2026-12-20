// Isolated only. Never overwrite the working registry or publish test data.
import {
  mkdir,
  readFile,
  writeFile,
  cp,
  mkdtemp,
  symlink,
} from "node:fs/promises";
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { resolve, join } from "node:path";
import { tmpdir } from "node:os";
import { writeArrayBuffer } from "geotiff";
import proj4 from "proj4";
import assert from "node:assert/strict";
import { validateRelease, validateSupplement } from "./city-release.mjs";

const root = await mkdtemp(join(tmpdir(), "synthetic-cities-"));
const cwd = join(root, "frontend");
const registry = "src/data/verified/city_releases.json";
const pilot = JSON.parse(
  await readFile("src/data/verified/delhi_b0_raster_meta.json"),
);
await mkdir(join(cwd, "src/data/verified"), { recursive: true });
if (process.argv.includes("--viewer")) {
  for (const f of [
    "src",
    "scripts",
    "public/data",
    "public/downloads",
    "public/api",
    "package.json",
    "tsconfig.json",
    "next.config.ts",
    "postcss.config.mjs",
    "tailwind.config.ts",
    ".prettierrc",
    "eslint.config.mjs",
  ])
    await cp(f, join(cwd, f), { recursive: true });
  await cp(".prod03", join(cwd, ".prod03"), {
    recursive: true,
    filter: (path) => !path.includes("pending"),
  });
  await symlink(resolve("node_modules"), join(cwd, "node_modules"), "junction");
  for (const f of ["public/native-b0", "public/previews", "public/images"]) {
    await cp(f, join(cwd, f), { recursive: true }).catch((e) => {
      if (e.code !== "ENOENT") throw e;
    });
  }
}
await writeFile(join(cwd, registry), "{}");
const sha = (b) => createHash("sha256").update(b).digest("hex");
for (const [city, epsg, step, lat, lon, value] of [
  ["kolkata", 32645, 60, 22.55, 88.37, -19],
  ["ahmedabad", 32643, 30, 23.05, 72.58, 13],
]) {
  const dataset = city + "-synthetic-test";
  const cache = join(cwd, ".prod03", city, dataset);
  await mkdir(cache, { recursive: true });
  const m = structuredClone(pilot);
  const dates =
    city === "kolkata"
      ? ["2020-01-02", "2020-01-14", "2020-02-07"]
      : ["2019-05-01", "2019-05-13"];
  const direction = city === "kolkata" ? "ascending" : "descending";
  Object.assign(m, {
    city_id: city,
    run_id: "synthetic_" + city,
    geometry: "Synthetic LOS " + direction,
    validation_grade: "TEST",
    validation_disclaimer: "Synthetic fixture only",
    source_crs_epsg: epsg,
    source_shape: [2, 2],
    reference_latlon: [lat, lon],
    posting_m: step,
    epoch_start: dates[0],
    epoch_end: dates.at(-1),
    epoch_count: dates.length,
  });
  const entry = {
    version: 1,
    dataset,
    meta: m,
    dates,
    pair_count: dates.length - 1,
    track: city === "kolkata" ? 12 : 34,
    direction,
    valid_pixels: 3,
    supplements: [],
  };
  const [x, y] = proj4(
    "EPSG:4326",
    "+proj=utm +zone=" + (epsg - 32600) + " +datum=WGS84 +units=m +no_defs",
    [lon, lat],
  );
  const arrays = [
    new Float32Array([value, 0, NaN, 2]),
    new Float32Array([1, 1, NaN, 1]),
    new Float32Array([0.875, 0.75, NaN, 1]),
    new Uint8Array([1, 1, 0, 1]),
  ];
  async function asset(filename, bytes) {
    await writeFile(join(cache, filename), bytes);
    return {
      filename,
      sha256: sha(bytes),
      size_bytes: bytes.length,
      license: "Synthetic",
      url:
        "https://github.com/YashMishra9/Dhara--Drishti/releases/download/" +
        dataset +
        "/" +
        filename,
    };
  }
  for (const [i, a] of m.release_assets.entries()) {
    const bytes = Buffer.from(
      writeArrayBuffer(arrays[i], {
        height: 2,
        width: 2,
        ModelPixelScale: [step, step, 0],
        ModelTiepoint: [0, 0, 0, x - step / 2, y + step / 2, 0],
        GTRasterTypeGeoKey: 1,
        GTModelTypeGeoKey: 1,
        ProjectedCSTypeGeoKey: epsg,
      }),
    );
    Object.assign(a, await asset(a.filename, bytes), { crs: "EPSG:" + epsg });
  }
  if (city === "kolkata") {
    const data = {
      city_id: city,
      run_id: m.run_id,
      dates,
      series_scale: 0.1,
      radius_hint_m: 90,
      cell_size_approx_m: 120,
      cells: [
        [
          lon,
          lat,
          3,
          0,
          -5.67,
          -15,
          1,
          -19,
          2,
          1,
          0.875,
          "test",
          [0, null, -30],
        ],
      ],
    };
    entry.supplements.push(
      await asset("grid.json", Buffer.from(JSON.stringify(data))),
    );
    assert.throws(() =>
      validateSupplement(entry, "grid.json", {
        ...data,
        dates: dates.slice(1),
      }),
    );
  }
  validateRelease(entry);
  assert.throws(() => validateRelease({ ...entry, track: 999 }));
  assert.throws(() =>
    validateRelease({
      ...entry,
      meta: { ...m, reference_latlon: [28.6, 77.1] },
    }),
  );
  assert.throws(() =>
    validateRelease({ ...entry, meta: { ...m, units: "mm" } }),
  );
  const unsafe = structuredClone(entry);
  unsafe.meta.release_assets[0].url = "file:///not-a-product";
  assert.throws(() => validateRelease(unsafe));
  assert.throws(() =>
    validateRelease({ ...entry, dates: [...dates].reverse() }),
  );
  assert.throws(() =>
    validateRelease({ ...entry, meta: { ...m, source_crs_epsg: 4326 } }),
  );
  const manifestPath = join(cache, "map_manifest.json");
  const bundle = {
    ...m,
    geometry: "LOS",
    config_hash: sha("synthetic-test-config"),
    shape: m.source_shape,
    crs_epsg: epsg,
    valid_pixel_count: 3,
    total_pixel_count: 4,
    transform: [step, 0, x - step / 2, 0, -step, y + step / 2],
  };
  await writeFile(manifestPath, JSON.stringify(bundle));
  const path = join(cwd, "manifest.json");
  async function register(e, success) {
    await writeFile(path, JSON.stringify(e));
    const result = spawnSync(
      process.execPath,
      [resolve("scripts/prepare-native.mjs"), "--register", path, manifestPath],
      { cwd, encoding: "utf8" },
    );
    assert.equal(result.status === 0, success, result.stderr);
  }
  const bad = structuredClone(entry);
  bad.meta.release_assets[0].sha256 = "a".repeat(64);
  await register(bad, false);
  await register({ ...entry, meta: { ...m, run_id: "foreign_run" } }, false);
  await register({ ...entry, valid_pixels: 4 }, false);
  await register({ ...entry, meta: { ...m, posting_m: step * 2 } }, false);
  assert.ok(!JSON.parse(await readFile(join(cwd, registry)))[city]);
  await register(entry, true);
  await register(entry, true);
  const registered = JSON.parse(await readFile(join(cwd, registry)))[city];
  const stats = registered.meta.summary_stats;
  assert.equal(stats.valid_pixel_count, 3);
  assert.equal(stats.coverage_pct, 75);
  assert.equal(stats.velocity_median_mmyr, value < 0 ? 0 : 2);
  const folder = join(cwd, "public/native-b0", city, dataset);
  for (const [name, key] of [
    ["index", "indexHash"],
    ["display", "displayHash"],
  ]) {
    const data = await readFile(join(folder, name + ".json"));
    assert.equal(sha(data), registered[key]);
    assert.equal(JSON.parse(data).epsg, epsg);
  }
}
console.log(root);
