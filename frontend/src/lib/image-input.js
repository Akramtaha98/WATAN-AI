export function validateImageDimensions(width, height) {
  if (![width, height].every(n => Number.isInteger(n) && n > 0)) {
    throw new Error('Imej tidak dapat dibaca.');
  }
  if (Math.min(width, height) < 224) {
    throw new Error('Imej terlalu kecil. Gunakan imej sekurang-kurangnya 224 × 224 piksel.');
  }
  if (Math.max(width, height) > 4096 || width * height > 12_000_000) {
    throw new Error('Resolusi maksimum ialah 4096 piksel dan 12 megapiksel.');
  }
  const scale = Math.min(1, 2048 / width, 2048 / height, Math.sqrt(1_000_000 / (width * height)));
  if (Math.min(Math.floor(width * scale), Math.floor(height * scale)) < 224) {
    throw new Error('Potongan imej terlalu sempit. Gunakan potongan yang lebih jelas dan seimbang.');
  }
}
