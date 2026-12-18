// Original UI sketches. Write only into a new preview directory.
const fs = require('node:fs');
const path = require('node:path');
const { Synth } = require('jfxr');
const dest = process.argv[2];
fs.mkdirSync(dest);
const presets = {
  focus: { frequency: 520, frequencySweep: -1600, decay: 0.07 },
  accept: { frequency: 440, frequencyJump1Onset: 27, frequencyJump1Amount: 50, decay: 0.26 },
  cancel: { frequency: 330, frequencySweep: -760, harmonics: 2, decay: 0.18 }
};
for (const [name, params] of Object.entries(presets)) {
  const spec = JSON.stringify({ _version: 1, _name: name, attack: 0.005,
    sustain: 0.015, amplification: 32, ...params }, null, 2);
  fs.writeFileSync(path.join(dest, name + '.jfxr'), spec + '\n');
  new Synth(spec).run(clip => {
    fs.writeFileSync(path.join(dest, name + '.wav'), clip.toWavBytes());
  });
}
