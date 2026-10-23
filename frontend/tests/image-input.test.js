import test from 'node:test';
import assert from 'node:assert/strict';
import {validateImageDimensions} from '../src/lib/image-input.js';

test('document and minimum image dimensions are accepted', () => {
  for (const size of [[224,224],[1000,1400],[3500,3000]]) {
    assert.doesNotThrow(() => validateImageDimensions(...size));
  }
});
test('small, excessively narrow, oversize and malformed dimensions are rejected', () => {
  for (const size of [[64,64],[223,448],[448,223],[224,4096],[4097,320],[4096,4096],[NaN,300],[0,300]]) {
    assert.throws(() => validateImageDimensions(...size));
  }
});
