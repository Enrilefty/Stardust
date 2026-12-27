//! Ideas under test, each off at 0. `setoption name Try value name:number;name:number`.
#[derive(Clone, Copy, Default)]
pub struct Tries {
    /// A null move that falls short of beta by less than this: one ply less.
    pub near: f32,
    /// 1: a stored cut must fit the kind of node, except with this many plies left or more.
    pub fit: f32,
    /// Expected cut nodes without a remembered move: the first moves get this many plies less.
    pub first: f32,
    /// Expected cut nodes whose stored search is at least this much shallower: one ply less.
    pub stale: f32,
    /// ProbCut: a ply less for each of this many centipawns the captures alone are above its bar.
    pub ada: f32,
    /// 1: no null move where a stored search already says the score is below beta.
    pub nohope: f32,
    /// Razoring at any depth: base margin, plus `razq` times the depth squared.
    pub raz: f32,
    pub razq: f32,
    /// Plies more for late moves where the stored score is at or below alpha.
    pub low: f32,
    /// 1: a rising score only shrinks the margin above beta if no piece of ours hangs.
    pub hang: f32,
    /// A stored score one ply short still cuts if it is this far beyond the bound.
    pub short: f32,
    /// 1: quiescence asks each capture to win back what is missing to alpha.
    pub need: f32,
    /// 1: a proven refutation by several moves teaches the score corrections.
    pub teach: f32,
}

impl Tries {
    pub fn apply(&mut self, text: &str) -> Result<(), String> {
        for part in text.split(';').filter(|p| !p.trim().is_empty()) {
            let bad = || format!("not name:number: {part}");
            let (name, x) = part.trim().split_once(':').ok_or_else(bad)?;
            let x: f32 = x.parse().map_err(|_| bad())?;
            *match name {
                "near" => &mut self.near,
                "fit" => &mut self.fit,
                "first" => &mut self.first,
                "stale" => &mut self.stale,
                "ada" => &mut self.ada,
                "nohope" => &mut self.nohope,
                "raz" => &mut self.raz,
                "razq" => &mut self.razq,
                "low" => &mut self.low,
                "hang" => &mut self.hang,
                "short" => &mut self.short,
                "need" => &mut self.need,
                "teach" => &mut self.teach,
                _ => return Err(format!("no such idea: {name}")),
            } = x;
        }
        Ok(())
    }
}
