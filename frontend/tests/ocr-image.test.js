import assert from "node:assert/strict";
import test from "node:test";
import { improveOcrContrast } from "../src/lib/ocr-image.js";

test("inverts dark screenshot backgrounds while keeping alpha intact", () => {
  const pixels = new Uint8ClampedArray([15, 30, 20, 255, 240, 240, 240, 255]);
  assert.equal(improveOcrContrast(pixels), true);
  assert.ok(pixels[0] > 240);
  assert.ok(pixels[4] < 20);
  assert.equal(pixels[3], 255);
});
test("preserves light document backgrounds and dark text", () => {
  const pixels = new Uint8ClampedArray([250, 250, 250, 255, 20, 20, 20, 255]);
  assert.equal(improveOcrContrast(pixels), false);
  assert.equal(pixels[0], 255);
  assert.equal(pixels[4], 0);
});
