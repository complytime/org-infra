// SPDX-License-Identifier: Apache-2.0
// Renovate configuration for complytime org.
// Manages Go toolchain patches and org-infra workflow source releases.
// org-infra overrides the Go-only manager list in its local renovate.json.
module.exports = {
  platform: 'github',
  onboarding: false,
  requireConfig: 'optional',
  autodiscover: true,
  autodiscoverFilter: ['complytime/*', '!complytime/org-infra'],
  globalExtends: [
    'github>complytime/org-infra:go-toolchain-patches',
  ],
};
