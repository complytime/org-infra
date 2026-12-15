// SPDX-License-Identifier: Apache-2.0
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { test } = require('node:test');
const config = require('../renovate.json');
const globalConfig = require('../renovate-config.js');
const goPreset = require('../go-toolchain-patches.json');

const root = path.join(__dirname, '..');
const workflowPath = '.github/workflows/reusable_compliance.yml';
const manager = config.customManagers[0];
// Exercise Renovate's matching separately from the structural Python validator.
function regexDependencies(content) {
  const pattern = new RegExp(manager.matchStrings[0], 'g');
  return [...content.matchAll(pattern)].map(({ groups }) => ({
    depName: groups.depName,
    currentValue: groups.currentValue,
  }));
}

const fixture = `
      - uses: actions/checkout@0123456789012345678901234567890123456789 # v7.0.1
        with:
          repository: complytime/complyctl
          ref: v1.2.3
          persist-credentials: false
      - uses: actions/checkout@0123456789012345678901234567890123456789 # v7.0.1
        with:
          repository: complytime/complytime-providers
          ref: v0.2.1
          path: _providers
      - uses: actions/checkout@0123456789012345678901234567890123456789 # v7.0.1
        with:
          path: _caller
          ref: \${{ github.sha }}
`;

test('extracts only the two stable source refs from the production workflow', () => {
  const dependencies = regexDependencies(fs.readFileSync(path.join(root, workflowPath), 'utf8'));
  assert.deepEqual(
    dependencies.map(({ depName }) => depName).sort((left, right) => left.localeCompare(right)),
    ['complytime/complyctl', 'complytime/complytime-providers'],
  );
  for (const { currentValue } of dependencies) {
    assert.match(currentValue, /^v\d+\.\d+\.\d+$/);
  }
});

test('preserves the release tag prefix and ignores action and caller refs', () => {
  assert.deepEqual(regexDependencies(fixture), [
    { depName: 'complytime/complyctl', currentValue: 'v1.2.3' },
    { depName: 'complytime/complytime-providers', currentValue: 'v0.2.1' },
  ]);
});

test('supports CRLF and trailing version comments', () => {
  const content = fixture
    .replace('ref: v1.2.3', 'ref: v1.2.3 # reviewed')
    .replaceAll('\n', '\r\n');
  assert.equal(regexDependencies(content)[0].currentValue, 'v1.2.3');
});

test('does not extract an unrelated repository checkout', () => {
  const unrelated = '\n          repository: other/complyctl\n          ref: v9.9.9\n';
  assert.deepEqual(regexDependencies(fixture + unrelated), regexDependencies(fixture));
});

for (const ref of ['main', 'latest', '${{ inputs.ref }}', 'v1.2.3-rc.1', 'v1.2', 'a'.repeat(40)]) {
  test(`does not match an unmanaged complyctl ref: ${ref}`, () => {
    const dependencies = regexDependencies(fixture.replace('ref: v1.2.3', `ref: ${ref}`));
    assert.deepEqual(
      dependencies,
      [{ depName: 'complytime/complytime-providers', currentValue: 'v0.2.1' }],
    );
  });
}

test('matches only the intended workflow file', () => {
  assert.equal(config.customManagers.length, 2);
  const pattern = manager.managerFilePatterns[0];
  const fileRegex = new RegExp(pattern.slice(1, -1));
  assert.equal(fileRegex.test(workflowPath), true);
  const otherPaths = ['.github/workflows/ci_compliance.yml', `copy/${workflowPath}`, 'action.yml'];
  for (const other of otherPaths) {
    assert.equal(fileRegex.test(other), false);
  }
});

test('the regex captures the version without consuming surrounding fields', () => {
  const regex = new RegExp(manager.matchStrings[0], 'g');
  const matches = [...fixture.matchAll(regex)];
  assert.equal(matches.length, 2);
  const updated = fixture.replace(regex, (match, ...args) => {
    const { currentValue } = args.at(-1);
    return match.replace(`ref: ${currentValue}`, 'ref: v9.9.9');
  });
  assert.equal((updated.match(/ref: v9\.9\.9/g) || []).length, 2);
  assert.equal(updated.includes('ref: ${{ github.sha }}'), true);
  assert.equal(updated.includes('path: _providers'), true);
  assert.equal((updated.match(/# v7\.0\.1/g) || []).length, 3);
});

test('the org-infra config does not enable Dependabot-owned managers', () => {
  assert.deepEqual(config.enabledManagers, ['custom.regex']);
  assert.equal(manager.datasourceTemplate, 'github-releases');
  assert.equal(manager.versioningTemplate, 'semver');
  assert.deepEqual(goPreset.enabledManagers, ['gomod']);
  assert.deepEqual(globalConfig.autodiscoverFilter, ['complytime/*', '!complytime/org-infra']);
  assert.deepEqual(globalConfig.globalExtends, [
    'github>complytime/org-infra:go-toolchain-patches',
    'github>complytime/org-infra:gaze-releases',
  ]);
});

test('release updates require review and can group the complete pair', () => {
  const rule = config.packageRules[0];
  assert.deepEqual(rule.matchDepNames, [
    'complytime/complyctl',
    'complytime/complytime-providers',
  ]);
  assert.deepEqual(rule.matchManagers, ['custom.regex']);
  assert.equal(rule.automerge, false);
  assert.equal(rule.ignoreUnstable, true);
  assert.equal(rule.separateMajorMinor, false);
  assert.equal(rule.groupName, 'compliance source releases');
});
