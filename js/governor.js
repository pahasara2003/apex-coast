// Picks the internal render scale from frame times. The canvas itself never changes size, so a change cannot flash.
export class Governor {
  constructor(scale = .9, min = .75) { Object.assign(this, { scale, min, avg: 16, wait: 0, before: 0, patience: 4, probing: false }); }
  use(scale, min) { Object.assign(this, { min, avg: 16, before: 0, patience: 4, probing: false }); this.set(scale); }          // another quality setting: where to start and how low it may go
  // dt: seconds since the last frame. Returns true when the scale changed.
  tick(dt) {
    if (dt > .5) return false;                                          // tab was hidden
    this.avg += (dt * 1000 - this.avg) * .06; if ((this.wait += dt) < 1.5) return false;
    const was = this.scale;
    if (this.before && this.avg > this.before * .96) { this.set(was / .88); this.before = 0; this.wait = -20; }       // fewer pixels did not help: the processor is the limit, so keep the sharpness
    else if (this.avg > 19 && was > this.min) { if (this.probing) this.patience = Math.min(60, this.patience * 2); this.before = this.probing ? 0 : this.avg; this.probing = false; this.set(was * .88); }
    else { this.before = 0; if (this.avg < 17.4 && was < 1 && this.wait > this.patience) { this.probing = true; this.set(was / .88); } }   // a steady 60 on a 60 Hz screen may hide spare time, so try one step up
    return this.scale !== was;
  }
  set(v) { this.scale = Math.max(this.min, Math.min(1, v)); this.wait = 0; }
}
