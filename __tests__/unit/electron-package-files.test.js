const fs = require('node:fs');
const path = require('node:path');

const root = path.resolve(__dirname, '../..');
const { build, main } = JSON.parse(
  fs.readFileSync(path.join(root, 'package.json'), 'utf8')
);

// Without `build.files` electron-builder packs the whole working directory:
// .venv, git-ignored private data under out/, receipts and every document.
describe('desktop package contains only the runtime files', () => {
  test('build.files is an explicit list of existing files', () => {
    expect(build.files.length).toBeGreaterThan(0);
    for (const file of build.files) {
      expect(file).not.toMatch(/[*!?{}]/);
      expect(fs.statSync(path.join(root, file)).isFile()).toBe(true);
    }
  });

  test('every file the main process loads is packaged', () => {
    const source = fs.readFileSync(path.join(root, main), 'utf8');
    const loaded = [
      ...source.matchAll(/require\('\.\/([^']+)'\)/g),
      ...source.matchAll(/path\.join\(__dirname, '([^']+)'\)/g),
      ...source.matchAll(/loadFile\('([^']+)'\)/g),
    ].map(([, file]) => (path.extname(file) ? file : `${file}.js`));

    expect(loaded).toHaveLength(3);
    expect(build.files).toEqual(expect.arrayContaining([main, ...loaded]));
  });
});
