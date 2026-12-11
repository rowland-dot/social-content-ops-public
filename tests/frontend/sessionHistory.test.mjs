import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { runInNewContext } from 'node:vm';
import { test } from 'node:test';

const require = createRequire(new URL('../../web/frontend/package.json', import.meta.url));
const ts = require('typescript');
const source = readFileSync(new URL('../../web/frontend/src/lib/store.ts', import.meta.url), 'utf8');
const { outputText } = ts.transpileModule(source, {
  compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS },
});

function storage(initial = {}) {
  const entries = new Map(Object.entries(initial));
  return {
    getItem: key => entries.get(key) ?? null,
    setItem: (key, value) => entries.set(key, String(value)),
    removeItem: key => entries.delete(key),
  };
}

function load(initial) {
  const localStorage = storage(initial);
  const sessionStorage = storage({ easel_tab_session: 'original', 'easel_pending_turn:original': 'pending' });
  const exports = {};
  runInNewContext(outputText, { exports, localStorage, sessionStorage, Date, Math });
  return { exports, localStorage, sessionStorage };
}

test('loading without the obsolete reset marker preserves existing conversation history and recovery', () => {
  const original = [{ id: 'original', messages: [{ role: 'user', content: '历史对话' }], created: 1 }];
  const state = load({ easel_sessions: JSON.stringify(original), easel_active_session: 'original' });
  assert.equal(JSON.stringify(state.exports.loadSessions()), JSON.stringify(original));
  assert.equal(state.exports.loadActiveId(), 'original');
  assert.equal(state.sessionStorage.getItem('easel_tab_session'), 'original');
  assert.equal(state.sessionStorage.getItem('easel_pending_turn:original'), 'pending');
});

test('legacy conversation history migrates rather than being deleted on first load', () => {
  const original = [{ id: 'original', messages: [{ role: 'user', content: '迁移的历史' }], created: 1 }];
  const previous = ['post', 'craft'].join('');
  const state = load({
    [`${previous}_sessions`]: JSON.stringify(original),
    [`${previous}_active_session`]: 'original',
  });
  assert.equal(JSON.stringify(state.exports.loadSessions()), JSON.stringify(original));
  assert.equal(state.exports.loadActiveId(), 'original');
  assert.equal(state.localStorage.getItem('easel_sessions'), JSON.stringify(original));
  assert.equal(state.localStorage.getItem(`${previous}_sessions`), null);
});

const chat = (id, created, messages = [{ role: 'user', content: id }]) => ({ id, title: id, created, messages });
const ids = list => Array.from(list, s => s.id);

test('a change is applied to the list as stored now, not to an older copy (issue 266)', () => {
  const state = load({ easel_sessions: JSON.stringify([chat('a', 3), chat('b', 2)]) });
  const older = state.exports.loadSessions();
  state.localStorage.setItem('easel_sessions', JSON.stringify([chat('new', 4), ...older]));
  const saved = state.exports.changeSessions(stored => stored.filter(s => s.id !== 'b'));
  assert.deepEqual(ids(saved), ['new', 'a']);
  assert.deepEqual(ids(JSON.parse(state.localStorage.getItem('easel_sessions'))), ['new', 'a']);
});

test('a changed conversation the stored list lacks is written back in its place, newest first', () => {
  const state = load({ easel_sessions: JSON.stringify([chat('c', 3), chat('a', 1)]) });
  const own = chat('b', 2);
  const saved = state.exports.changeSessions(stored =>
    state.exports.patchSession(stored, 'b', s => ({ ...s, title: '改' }), own));
  assert.deepEqual(ids(saved), ['c', 'b', 'a']);
  assert.equal(saved[1].title, '改');
  assert.equal(own.title, 'b');
  assert.deepEqual(ids(state.exports.changeSessions(stored => state.exports.patchSession(stored, 'zz', s => s))), ['c', 'b', 'a']);
});

test('a save keeps one empty conversation, the newest, and at most 100 in all, dropping the oldest', () => {
  const hundred = Array.from({ length: 100 }, (_, n) => chat(`s${n}`, 1000 - n));
  const state = load({ easel_sessions: JSON.stringify(hundred) });
  const empty = created => chat(`empty${created}`, created, []);
  const saved = state.exports.changeSessions(stored => [empty(2000), empty(1500), ...stored]);
  assert.equal(saved.length, 100);
  assert.deepEqual(ids(saved).slice(0, 2), ['empty2000', 's0']);
  assert.equal(ids(saved).at(-1), 's98');
});
