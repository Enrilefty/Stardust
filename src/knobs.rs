//! The search's switches, at the values it plays with since 2026-12-27 (fewest positions to each
//! depth); `careful` gives those from before. Features still under test are off by default. Set them
//! with the UCI option `Knobs`, as `name:value;name:value`. A feature that earns its place moves into the
//! search proper; the rest are deleted.

macro_rules! knobs {
    ($($(#[$doc:meta])* $name:ident = $default:expr,)*) => {
        #[derive(Clone, Copy, Debug, PartialEq)]
        pub struct Knobs { $($(#[$doc])* pub $name: f32,)* }

        impl Default for Knobs {
            fn default() -> Self { Knobs { $($name: $default,)* } }
        }

        impl Knobs {
            pub const NAMES: &'static [&'static str] = &[$(stringify!($name),)*];

            pub fn get_mut(&mut self, name: &str) -> Option<&mut f32> {
                match name { $(stringify!($name) => Some(&mut self.$name),)* _ => None }
            }
        }
    };
}

knobs! {
    /// Check extension: 1 everywhere, 2 on the main line only, 0 nowhere.
    chk = 0.0,
    /// Several moves refute: return when the shallow search reaches beta itself.
    multi = 1.0,
    /// Plies taken from a remembered move that is not singular: at beta, and at expected cut nodes.
    neg = 2.0,
    negcut = 1.0,
    /// A third ply for a singular move this many margins beyond the double one (0: never).
    triple = 0.0,
    /// Shallowest depth where singular moves are looked for.
    singfrom = 7.0,
    /// Weights of the histories: by square, one move back, two back, four and six back, by pawns, near the root.
    hsq = 1.0,
    h1 = 1.0,
    h2 = 1.0,
    h4 = 0.0,
    hpawn = 0.0,
    hroot = 0.0,
    /// Penalty for moves tried before the best one, against its bonus.
    malus = 1.0,
    /// Credit for the previous quiet move when nothing here beats alpha.
    prior = 0.0,
    /// Good captures reduced too: this much is added to their reduction (0: never reduced).
    capred = 0.0,
    /// More reduction when the child's own children keep failing high.
    cutoffs = 0.0,
    /// Less reduction for positions once on a main line.
    ttpv = 0.0,
    /// Less reduction where the static score has been wrong: plies for each 100 of correction.
    corr = 0.0,
    /// After a reduced move beats the best score by this many hundredths, search a ply deeper (0: never).
    deeper = 0.0,
    /// After it beats alpha by less than this over the best score, a ply shallower.
    shallower = 0.0,
    /// Quiet moves judged by the depth left after their reduction.
    judge = 0.0,
    /// Null move: plies more, only at expected cut nodes, a check by real moves from this depth.
    nullr = 0.0,
    nullcut = 0.0,
    nullcheck = 0.0,
    /// Plies fewer for later moves once one has raised alpha, at depths 3 to 12.
    raised = 0.0,
    /// How far cutoff scores are pulled towards beta (0 none, 0.5 halfway): static cuts, then search cuts.
    pull = 0.0,
    pullcut = 0.0,
    /// One more ply less without a remembered move at expected cut nodes.
    iircut = 0.0,
    /// A remembered score this far above beta, up to four plies shallower, ends the node (0: never).
    smallprob = 0.0,
    /// Reverse futility: deeper limit (added to today's), off when the remembered move is quiet beyond depth 7.
    rfpmore = 0.0,
    /// Moves skipped by count at any depth.
    countall = 0.0,
    /// Futility raises the best score.
    futbest = 0.0,
    /// Quiescence: at most this many captures a node (0: all).
    qsmax = 0.0,
    /// A base and a slope added to every late-move reduction.
    lmrbase = 0.0,
    lmrhist = 0.0,
    lmrcut = 0.0,
    /// Credit for a quiet move from the change in static score it made: history points for each
    /// centipawn, and the change that counts as nothing (moving at all is worth something).
    gain = 0.0,
    gainzero = 0.0,
    /// Reply look-ahead: from this depth (0: never), a quiet move is ordered also by what the
    /// table knows of the position after it. Points for each centipawn better than the static
    /// score; 1 to do so only without a remembered move; 1 to return at once when a stored
    /// reply already proves the move reaches beta.
    look = 2.0,
    lookw = 0.0,
    lookonly = 0.0,
    lookcut = 1.0,
    /// Attack awareness. 1: the history by square is kept apart for moves that leave or enter
    /// an attacked square. Points for each centipawn saved by a piece that leaves a square where
    /// a cheaper piece attacks it, and lost by one that enters such a square.
    split = 0.0,
    flee = 0.0,
    blunder = 0.0,
    /// Ordering points for a quiet move that gives check without losing material.
    checks = 0.0,
    /// Where the static score stayed within a band over this many plies (0: off), a node is
    /// searched a ply shallower; the band in centipawns, divided by the depth.
    calm = 4.0,
    calmband = 150.0,
    /// 1: a side that can repeat an earlier position with its next move scores at least a draw.
    soon = 1.0,
    /// How careful each shallow cut is, against today: its margin (or count) times this.
    futx = 0.6,
    rfpx = 0.6,
    cntx = 0.4,
    seex = 1.0,
    histx = 1.0,
    razx = 1.0,
    deltax = 1.0,
    /// In check: 1 lets the shallow rules drop late quiet escapes that give up material or come
    /// after this many; in quiescence, 1 stops at the first quiet escape that does not lose.
    escape = 0.0,
    qescape = 0.0,
    /// The part of a ply lost in rounding a reduction is carried down the line (0: forgotten).
    carry = 0.0,
    /// A quiet remembered move that refutes the position from the table gets its history reward.
    ttcredit = 0.0,
}

impl Knobs {
    /// Applies `name:value;name:value`.
    pub fn apply(&mut self, text: &str) -> Result<(), String> {
        for part in text.split(';').map(str::trim).filter(|p| !p.is_empty()) {
            let (name, value) = part.split_once(':').ok_or(format!("not name:value: {part}"))?;
            let value = value.parse().map_err(|_| format!("not a number: {part}"))?;
            *self.get_mut(name).ok_or(format!("no knob {name}"))? = value;
        }
        Ok(())
    }
}

impl Knobs {
    /// The larger, more careful tree from before 2026-12-27. StarWanderer keeps it: the rules added
    /// then are hand-written pruning, which that engine does without.
    pub fn careful() -> Self {
        Knobs {
            chk: 1.0,
            multi: 0.0,
            neg: 1.0,
            negcut: 0.0,
            look: 0.0,
            lookw: 30.0,
            lookcut: 0.0,
            soon: 0.0,
            calm: 0.0,
            calmband: 60.0,
            cntx: 1.0,
            futx: 1.0,
            rfpx: 1.0,
            ..Default::default()
        }
    }
}
