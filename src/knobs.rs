//! Settings of the search's newer rules, all in one place so that they can be tuned together.
//!
//! Read once from the variable `KNOBS` ("name=value,name=value"); names left out keep their value.
use std::sync::LazyLock;

macro_rules! knobs {
    ($($(#[$doc:meta])* $name:ident = $value:expr;)*) => {
        #[derive(Clone, Debug)]
        pub struct Knobs { $($(#[$doc])* pub $name: f32,)* }

        impl Knobs {
            pub const NAMES: &[&str] = &[$(stringify!($name)),*];

            fn new() -> Self {
                Knobs { $($name: $value,)* }
            }
            fn set(&mut self, name: &str, value: f32) -> bool {
                match name {
                    $(stringify!($name) => self.$name = value,)*
                    _ => return false,
                }
                true
            }
        }
    };
}

knobs! {
    /// Quiet moves are judged by the depth they would really get. 0 keeps the older rules.
    real = 1.0;
    /// Futility: this far below alpha at no depth, more for each ply, and for the network's doubt.
    fut_base = 55.0;
    fut_ply = 60.0;
    fut_doubt = 1.0;
    fut_reach = 8.0;
    /// Quiet moves with a history below this times the depth are skipped.
    hist_ply = 3500.0;
    hist_reach = 5.0;
    /// Quiet moves may lose this much times the square of their depth.
    see_quiet = 18.0;
    /// Captures: below alpha at no depth, per ply, and the share of capture history.
    cap = 1.0;
    cap_base = 120.0;
    cap_ply = 110.0;
    cap_hist = 0.01;
    cap_reach = 6.0;
    /// Reductions: from the second move on, and captures too.
    early = 1.0;
    cap_red = 0.7;
    red_add = 0.0;
    /// A reduced move that beats alpha by much is searched a ply deeper, barely a ply less.
    more = 40.0;
    less = 6.0;
    /// Weight of older moves (4 plies back) and of the pawn structure in the history.
    old = 0.5;
    pawns = 0.5;
    /// A reward is this much larger where the network had not seen the result coming.
    surprise = 0.3;
    /// The move before is rewarded when nothing here beats alpha.
    prior = 0.5;
}

pub static KNOBS: LazyLock<Knobs> = LazyLock::new(|| {
    let mut k = Knobs::new();
    for pair in std::env::var("KNOBS").unwrap_or_default().split(',').filter(|p| !p.is_empty()) {
        let (name, value) = pair.split_once('=').unwrap_or((pair, ""));
        let known = value.parse().is_ok_and(|v| k.set(name, v));
        assert!(known, "KNOBS: {pair}? One of {:?}", Knobs::NAMES);
    }
    k
});
