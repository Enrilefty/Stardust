//! Ideas under test, each off at 0. `setoption name Try value name:number;name:number`.
#[derive(Clone, Copy, Default)]
pub struct Tries {
    /// Quiet moves are skipped by count and history only once some move scores at least
    /// the evaluation less this many centipawns.
    pub hold: f32,
    /// Added to the order of quiet moves by a piece that would be lost where it stands.
    pub esc: f32,
    /// 1: with quiet moves skipped, the result is not below the evaluation (nor above alpha).
    pub floor: f32,
    /// The network's scores times this; 0 leaves them.
    pub size: f32,
    /// The network's expected errors times this; 0 leaves them.
    pub unc: f32,
}

impl Tries {
    pub fn apply(&mut self, text: &str) -> Result<(), String> {
        for part in text.split(';').filter(|p| !p.trim().is_empty()) {
            let bad = || format!("not name:number: {part}");
            let (name, x) = part.trim().split_once(':').ok_or_else(bad)?;
            let x: f32 = x.parse().map_err(|_| bad())?;
            *match name {
                "hold" => &mut self.hold,
                "esc" => &mut self.esc,
                "floor" => &mut self.floor,
                "size" => &mut self.size,
                "unc" => &mut self.unc,
                _ => return Err(format!("no such idea: {name}")),
            } = x;
        }
        Ok(())
    }
}
