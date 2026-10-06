// Turn light text on dark screenshots into dark text on a light background.
// Preserve the photo itself; preprocessing is applied only to the OCR canvas.
export function improveOcrContrast(pixels) {
  let luminance = 0;
  let samples = 0;
  for (let index = 0; index < pixels.length; index += 64) {
    luminance += pixels[index] * 0.299 + pixels[index + 1] * 0.587 + pixels[index + 2] * 0.114;
    samples += 1;
  }
  const dark = samples > 0 && luminance / samples < 125;
  for (let index = 0; index < pixels.length; index += 4) {
    let gray = pixels[index] * 0.299 + pixels[index + 1] * 0.587 + pixels[index + 2] * 0.114;
    // Flatten differently coloured chat bubbles as well as the page background.
    // A simple inversion leaves grey panels that OCR may classify as graphics.
    gray = dark ? (gray >= 140 ? 0 : 255)
      : Math.max(0, Math.min(255, Math.round((gray - 128) * 1.35 + 128)));
    pixels[index] = pixels[index + 1] = pixels[index + 2] = gray;
  }
  return dark;
}
