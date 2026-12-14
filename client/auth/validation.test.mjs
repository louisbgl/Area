import assert from 'node:assert/strict';
import { test } from 'node:test';
import { checkEmail, checkNewPassword, checkPassword } from './validation.ts';

test('email', () => {
  assert.equal(checkEmail(''), 'required');
  assert.equal(checkEmail('  '), 'required');
  assert.equal(checkEmail('alice'), 'invalidEmail');
  assert.equal(checkEmail('alice@example'), 'invalidEmail');
  assert.equal(checkEmail(' alice@example.com '), null);
});

test('new password: 12 to 128 characters, like the server', () => {
  assert.equal(checkNewPassword(''), 'required');
  assert.equal(checkNewPassword('a'.repeat(11)), 'passwordLength');
  assert.equal(checkNewPassword('a'.repeat(12)), null);
  assert.equal(checkNewPassword('a'.repeat(128)), null);
  assert.equal(checkNewPassword('a'.repeat(129)), 'passwordLength');
});

test('login password: only required', () => {
  assert.equal(checkPassword(''), 'required');
  assert.equal(checkPassword('short'), null);
});
