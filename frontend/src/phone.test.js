import assert from 'node:assert/strict';
import { test } from 'node:test';
import { normalizePhoneNumber } from './phone.js';

test('accepts Qatar numbers with a country code', () => {
  for (const value of ['+97455123456', '+974 5512 3456', '974-5512-3456', '0097455123456']) {
    assert.equal(normalizePhoneNumber(value), '+97455123456');
  }
});

test('keeps accepting Indian mobile numbers', () => {
  for (const value of ['9876543210', '+91 98765 43210', '09876543210', '919876543210', '9745512345']) {
    assert.equal(normalizePhoneNumber(value), value === '9745512345' ? '9745512345' : '9876543210');
  }
});

test('rejects incomplete, unsupported and non-numeric values', () => {
  for (const value of ['55123456', '+97415123456', '+9745512345', '12345', '+447911123456', 'call me', '']) {
    assert.equal(normalizePhoneNumber(value), '');
  }
});
