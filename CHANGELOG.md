# CHANGELOG

<!-- version list -->

## v0.16.0 (2026-12-31)

### Features

- **vacuum**: Experimental global room order
  ([`aadc51a`](https://github.com/bressanmarcos/tucli/commit/aadc51a67305f5f783a669b6e194805a9eccc524))


## v0.15.0 (2026-12-31)

### Bug Fixes

- **vacuum**: Read map width and height at the right header offset
  ([`8c2c89f`](https://github.com/bressanmarcos/tucli/commit/8c2c89fec217f4f98449360648641d56965adb74))

### Build System

- **deps**: Bump tinytuya
  ([`667c241`](https://github.com/bressanmarcos/tucli/commit/667c241af36b3c5dd709ba01b236476692c78f98))

### Features

- **vacuum**: Write cleaning schedules
  ([`1fc4732`](https://github.com/bressanmarcos/tucli/commit/1fc4732b5c4a5a247cd45c1c65de051ddf706c9d))

### Refactoring

- **vacuum**: Name schedule frame constants
  ([`b107a05`](https://github.com/bressanmarcos/tucli/commit/b107a05e9b13b25550ea85853d0dd7307e483d1f))


## v0.14.0 (2026-12-15)

### Features

- **vacuum**: Decode cleaning schedules
  ([`df1334d`](https://github.com/bressanmarcos/tucli/commit/df1334dab60cae4bbbd460f70ab044597beb0bfd))


## v0.13.0 (2026-12-15)

### Features

- **vacuum**: Add per-room property commands
  ([`5ca23c0`](https://github.com/bressanmarcos/tucli/commit/5ca23c0c90304c989e5f6cbad6944e1e290e0bef))


## v0.12.0 (2026-12-15)

### Features

- **lamp**: Add sleep and wake-up plans
  ([`8997026`](https://github.com/bressanmarcos/tucli/commit/89970260931b794b2ca93b60c9c68e131b8b266c))


## v0.11.0 (2026-12-15)

### Features

- **lamp**: Decode circadian rhythm and toggle it
  ([`129a450`](https://github.com/bressanmarcos/tucli/commit/129a4506185a5030fcef7b61f5bea2470f836fc3))


## v0.10.0 (2026-12-14)

### Features

- **feeder**: Decode and set the meal plan
  ([`97a7593`](https://github.com/bressanmarcos/tucli/commit/97a75934b7bf8b78aac2b24b0b2066b0687acdeb))


## v0.9.0 (2026-12-14)

### Features

- **vacuum**: Add manual drive command
  ([`2d6896e`](https://github.com/bressanmarcos/tucli/commit/2d6896e74ba83854f6b6a1cbab066c31f7428f33))


## v0.8.0 (2026-12-14)

### Features

- **vacuum**: Report consumables and totals in status
  ([`75ed796`](https://github.com/bressanmarcos/tucli/commit/75ed7966de625ed4cf10d2d99c5440aaa068b938))


## v0.7.0 (2026-12-14)

### Features

- **vacuum**: Add setting toggles and dust collection
  ([`421ff7d`](https://github.com/bressanmarcos/tucli/commit/421ff7d2f0511d7c170eef32b202c9676dbe6b8b))


## v0.6.0 (2026-12-14)

### Features

- **lamp**: Add do-not-disturb and power-memory commands
  ([`4878229`](https://github.com/bressanmarcos/tucli/commit/4878229e8c98df719a6884d3ca8854ad5092df77))


## v0.5.0 (2026-12-14)

### Features

- **lamp**: Add scene and timer commands
  ([`e0c8cb4`](https://github.com/bressanmarcos/tucli/commit/e0c8cb46476f06a0140565c370f979e920f1ce6a))


## v0.4.0 (2026-12-13)

### Bug Fixes

- **local**: Single-packet writes, nowait frames, version override
  ([`5d9f022`](https://github.com/bressanmarcos/tucli/commit/5d9f02237c5d8a6b8ca718523c441fe58c19e3e8))

### Features

- **lamp**: Accept PCM audio on stdin for music sync
  ([`9a629b6`](https://github.com/bressanmarcos/tucli/commit/9a629b6d65a835164722e66966f59c14e5a22888))

- **lamp**: Add music sync from local audio
  ([`6dd93f1`](https://github.com/bressanmarcos/tucli/commit/6dd93f111cc1c65f80b7478f55a14e2e2aec0d82))


## v0.3.0 (2026-12-13)

### Build System

- **deps**: Bump actions/checkout from 4 to 7
  ([`1432f2e`](https://github.com/bressanmarcos/tucli/commit/1432f2e589cd62b72e893bba117c8883c8f4ee76))

- **deps**: Bump actions/download-artifact from 4 to 8
  ([`9f40cd7`](https://github.com/bressanmarcos/tucli/commit/9f40cd71759ae0a1b67c606cb534f94c5a2cfb4e))

- **deps**: Bump actions/upload-artifact from 4 to 7
  ([`fbadae2`](https://github.com/bressanmarcos/tucli/commit/fbadae29fafaa0087811aff1d3b99807fab6732b))

- **deps**: Bump astral-sh/setup-uv from 5 to 7
  ([`0ed01ea`](https://github.com/bressanmarcos/tucli/commit/0ed01ea2044b50d69df48682ea0a3b25c9bf8c6f))

### Continuous Integration

- Add Dependabot updates for uv and GitHub Actions
  ([`4068c91`](https://github.com/bressanmarcos/tucli/commit/4068c919cd68372a80e9a5ffa8cdc496bb2945d9))

- Group Dependabot updates
  ([`0939b62`](https://github.com/bressanmarcos/tucli/commit/0939b62e2df43fb8f22bb6ea28c3019fc56e6e89))

- **release**: Push with the release app token
  ([`80d673d`](https://github.com/bressanmarcos/tucli/commit/80d673df36ac38b757579e286a2aa28a34184b8e))

### Documentation

- Add funding links
  ([`2e73465`](https://github.com/bressanmarcos/tucli/commit/2e734651e2ed0491cfc5393d534365019826174b))

- **devices**: Spell out Tuya category codes
  ([`41b4ff0`](https://github.com/bressanmarcos/tucli/commit/41b4ff0e1726b0d2a2ee37c0edaac7c4402f3433))

### Features

- **lamp**: Add color and white commands
  ([`07b384b`](https://github.com/bressanmarcos/tucli/commit/07b384b5d33f0729506e66b0a4d727bf891e3b48))

### Refactoring

- **devices**: Colocate schema and command groups with profiles
  ([`b222387`](https://github.com/bressanmarcos/tucli/commit/b222387720043e602e1c3677da730189c8ce0561))


## v0.2.3 (2026-12-13)

### Bug Fixes

- **devices**: Recognize profiles by schema signature
  ([`c0e07c2`](https://github.com/bressanmarcos/tucli/commit/c0e07c29227a11c42706ec6c1e50147a884644b5))


## v0.2.2 (2026-12-13)

### Bug Fixes

- **setup**: Parse the real signing block layout for the cert
  ([`306428d`](https://github.com/bressanmarcos/tucli/commit/306428d2dc0d5115983fa08761c20030807dad8c))


## v0.2.1 (2026-12-13)

### Bug Fixes

- **setup**: Parse dex, manifest and signing block in APK extractor
  ([`d0b81e9`](https://github.com/bressanmarcos/tucli/commit/d0b81e90bba3da9196b9c838b4047e960008ba50))


## v0.2.0 (2026-12-12)

### Chores

- Add project URLs and typed classifier
  ([`d2ed3c6`](https://github.com/bressanmarcos/tucli/commit/d2ed3c6e15749667eb2c488f652987eda41c432f))

- Ignore .env variants except the example
  ([`dd60ff7`](https://github.com/bressanmarcos/tucli/commit/dd60ff7dd3ecb3bec261879d5e799bc4b1f26783))

### Documentation

- Add badges to README
  ([`fec93ec`](https://github.com/bressanmarcos/tucli/commit/fec93ecc8179802c680d4ddc95efe96685f8d52b))

- Add contributing guide, code of conduct, security policy and templates
  ([`932ed44`](https://github.com/bressanmarcos/tucli/commit/932ed441b8bab22940c14697c86e210a33bc6ced))

- Add tucli logo (dark/light) and social preview
  ([`41a5c2f`](https://github.com/bressanmarcos/tucli/commit/41a5c2fc4cd9a94c3db83f382c5ffb29b3d67bc1))

- Document the implemented commands and setup flow
  ([`345a197`](https://github.com/bressanmarcos/tucli/commit/345a19776119b28629f0ae5a8cf6a0e4b1a7c908))

- Rewrite README with logo hero and badges
  ([`1226d70`](https://github.com/bressanmarcos/tucli/commit/1226d7031dd7620fe247e4b0c80d85c08805f2a6))

### Features

- **cli**: Add setup, login, homes, devices, dps and device commands
  ([`c605f43`](https://github.com/bressanmarcos/tucli/commit/c605f43e155eebed62c2da15c90267611fbd03ef))

- **core**: Add profile config, ThingClips signer and mobile API client
  ([`5e56006`](https://github.com/bressanmarcos/tucli/commit/5e560068a1437935b11ffce69ee51918a3592359))

- **devices**: Add schema model, transports and vacuum/lamp/feeder profiles
  ([`fcb8407`](https://github.com/bressanmarcos/tucli/commit/fcb8407f897cec8dce60eedeb35e6351099094d6))

- **setup**: Add APK credential extractor with t_s.bmp decoder
  ([`0609578`](https://github.com/bressanmarcos/tucli/commit/060957899ac10ce21f0112a25ff3d0ff21e48bb8))


## v0.1.0 (2026-12-12)

- Initial Release
