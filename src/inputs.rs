//! All inputs of the v5 network, numbered in one row of tables.
//!
//! Seen from one side as in `pairs.rs`: own pieces first, the board turned so that this side plays
//! up it, and mirrored when its king stands on files e to h. Kinds are 0 to 5 for pawn to king.
//!
//! | First row | Rows | Table |
//! |---|---|---|
//! | 0 | 90,112 | Pieces: `((king_slot * 4 + class) * 11 + plane) * 64 + square`; the plane is the kind for own pieces, 6 + kind for others, and 5 for both kings |
//! | 90,112 | 54,236 | Attack pairs, `pairs.rs` |
//! | 144,348 | 1,280 | Verdicts: `((verdict * 2 + side) * 5 + kind) * 64 + square` |
//! | 145,628 | 1,488 | Pawn pairs |
//! | 147,116 | 96 | Passed pawns: `side * 48 + square - 8` |
//! | 147,212 | 2,998 | Material |
//!
//! **Class** of a side: 2 if the opponent has a queen, plus 1 if its rooks count twice and its
//! minor pieces once make 5 or more.
//!
//! **Verdicts**, from who attacks and protects a piece now, whoever is to move; not for kings.
//! 0, lost: attacked by a cheaper piece, or attacked and not protected. 1, even: not lost, and
//! attacked by a piece of the same worth. Knights and bishops are worth the same, and a king
//! attacks only what is not protected, as the rule for lost already has it. Pins and pieces behind
//! others are left out. No row for any other piece.
//!
//! **Pawn pairs**: pawns are `side * 48 + square - 8`. A row for each two of them, the lower number
//! first, on the same or neighbouring files and on different squares, in order of the first and
//! then of the second.
//!
//! **Passed**: no opposing pawn further up on its own file or a neighbouring one.
//!
//! **Material**: with `sign = min(knights, 2) + 3 min(bishops, 2) + 9 min(rooks, 2) + 27 min(queens, 1)`
//! of each side, `own sign * 54 + other sign`; then 2,916 `+ own pawns * 9 + other pawns`; and 2,997
//! if each side has just one bishop and they stand on squares of different colours.
use crate::attacks;
use crate::board::Board;
use crate::nnue::{king_slot, mirrored};
use crate::pairs;
use crate::types::*;
use std::sync::LazyLock;

pub const PAIRS: usize = 90_112;
pub const VERDICTS: usize = PAIRS + 54_236;
pub const PAWNS: usize = VERDICTS + 1_280;
pub const PASSED: usize = PAWNS + 1_488;
pub const MATERIAL: usize = PASSED + 96;
pub const ROWS: usize = MATERIAL + 2_998;
const DARK: Bitboard = 0xAA55_AA55_AA55_AA55;
const NONE: u16 = u16::MAX;

/// The row of two pawns, the lower number first.
static PAWN_PAIRS: LazyLock<Vec<[u16; 96]>> = LazyLock::new(|| {
    let mut next = 0;
    (0..96)
        .map(|p| {
            std::array::from_fn(|q| {
                if q <= p || p % 48 == q % 48 || (p % 8).abs_diff(q % 8) > 1 {
                    return NONE;
                }
                next += 1;
                next - 1
            })
        })
        .collect()
});

/// What a colour attacks with its pawns, then with minor pieces, rooks, queens and the king.
fn tiers(board: &Board, c: Color) -> [Bitboard; 5] {
    let mut t = [0; 5];
    for (k, tier) in Kind::ALL.into_iter().zip([0, 1, 1, 2, 3, 4]) {
        for sq in Squares(board.bb(c, k)) {
            t[tier] |= match k {
                Kind::Pawn => attacks::pawn(c, sq),
                Kind::King => attacks::king(sq),
                _ => attacks::piece(k, sq, board.occ()),
            };
        }
    }
    t
}

/// The pieces of each colour whose exchange is lost, and those whose exchange is even.
pub fn verdicts(board: &Board) -> [[Bitboard; 2]; 2] {
    let by = Color::ALL.map(|c| tiers(board, c));
    Color::ALL.map(|c| {
        let (theirs, ours) = (&by[(!c).idx()], &by[c.idx()]);
        let kinds = [
            board.bb(c, Kind::Pawn),
            board.bb(c, Kind::Knight) | board.bb(c, Kind::Bishop),
            board.bb(c, Kind::Rook),
            board.bb(c, Kind::Queen),
        ];
        let any = |t: &[Bitboard]| t.iter().fold(0, |a, b| a | b);
        let (attacked, protected) = (any(theirs), any(ours));
        let (mut lost, mut even) = (0, 0);
        for (i, pieces) in kinds.into_iter().enumerate() {
            let gone = pieces & (any(&theirs[..i]) | attacked & !protected);
            lost |= gone;
            even |= pieces & theirs[i] & !gone;
        }
        [lost, even]
    })
}

/// The class of the material that `view` faces.
pub fn class(board: &Board, view: Color) -> usize {
    let n = |k| board.bb(!view, k).count_ones();
    let heavy = 2 * n(Kind::Rook) + n(Kind::Knight) + n(Kind::Bishop) >= 5;
    2 * (n(Kind::Queen) > 0) as usize + heavy as usize
}

fn sign(board: &Board, c: Color) -> usize {
    let n = |k, most| (board.bb(c, k).count_ones() as usize).min(most);
    n(Kind::Knight, 2) + 3 * n(Kind::Bishop, 2) + 9 * n(Kind::Rook, 2) + 27 * n(Kind::Queen, 1)
}

/// The set of small layers for the side to move.
pub fn stack(board: &Board) -> usize {
    let queen = |c| (board.bb(c, Kind::Queen) != 0) as usize;
    crate::nnue::bucket(board) + 8 * queen(board.stm) + 16 * queen(!board.stm)
}

#[inline]
fn flip(board: &Board, view: Color) -> u8 {
    (if view == Color::White { 0 } else { 56 }) ^ if mirrored(board, view) { 7 } else { 0 }
}

/// What a move changes, before it is seen from a side.
#[derive(Clone, Default)]
pub struct Change {
    gone: pairs::Pairs,
    come: pairs::Pairs,
    /// The boards `judged` belongs to, by their hash.
    keys: [u64; 2],
    judged: [[[Bitboard; 2]; 2]; 2],
    pawns: bool,
    material: bool,
    none: bool,
}

impl Change {
    pub fn between(&mut self, old: &Board, new: &Board) {
        let same = |k| Color::ALL.into_iter().all(|c| old.bb(c, k) == new.bb(c, k));
        self.none = Kind::ALL.into_iter().all(same);
        if self.none {
            return;
        }
        self.gone.clear();
        self.come.clear();
        pairs::changes(old, new, &mut self.gone, &mut self.come);
        // The position before is usually the one after of the last update.
        let known = self.keys.iter().position(|&k| k == old.hash && k != 0);
        let was = known.map_or_else(|| verdicts(old), |i| self.judged[i]);
        self.judged = [was, verdicts(new)];
        self.keys = [old.hash, new.hash];
        self.pawns = !same(Kind::Pawn);
        self.material = Color::ALL.into_iter().any(|c| {
            Kind::ALL.into_iter().any(|k| old.bb(c, k).count_ones() != new.bb(c, k).count_ones())
        });
    }

    /// The rows that go and come for `view`. False if the board is mirrored now and was not, or
    /// the other way round: then every row is another one.
    pub fn rows(
        &self,
        old: &Board,
        new: &Board,
        view: Color,
        mut gone: impl FnMut(u32),
        mut come: impl FnMut(u32),
    ) -> bool {
        if self.none {
            return true;
        }
        let f = flip(old, view);
        if f != flip(new, view) {
            return false;
        }
        for p in self.gone.all() {
            p.seen(view, f).into_iter().for_each(|x| gone(PAIRS as u32 + x));
        }
        for p in self.come.all() {
            p.seen(view, f).into_iter().for_each(|x| come(PAIRS as u32 + x));
        }
        let (a, b) = (block(old, view), block(new, view));
        let [was, is] = &self.judged;
        for c in Color::ALL {
            for k in Kind::ALL {
                let (x, y) = (old.bb(c, k), new.bb(c, k));
                let (x, y) = if a == b { (x & !y, y & !x) } else { (x, y) };
                for sq in Squares(x) {
                    gone(piece(a, view, c, k, sq.0 ^ f));
                }
                for sq in Squares(y) {
                    come(piece(b, view, c, k, sq.0 ^ f));
                }
            }
            for v in 0..2 {
                let (x, y) = (was[c.idx()][v], is[c.idx()][v]);
                for (squares, board, out) in [
                    (x & !y, old, &mut gone as &mut dyn FnMut(u32)),
                    (y & !x, new, &mut come as &mut dyn FnMut(u32)),
                ] {
                    for sq in Squares(squares) {
                        if let Some((_, k)) = board.piece_at(sq) {
                            out(verdict(v, view, c, k, sq.0 ^ f));
                        }
                    }
                }
            }
        }
        if self.pawns {
            let (x, y) = (Pawns::of(old, view), Pawns::of(new, view));
            x.unlike(&y, &mut gone);
            y.unlike(&x, &mut come);
        }
        if self.material {
            material(old, view, &mut gone);
            material(new, view, &mut come);
        }
        true
    }
}

fn block(board: &Board, view: Color) -> usize {
    (king_slot(board, view) * 4 + class(board, view)) * 11
}

#[inline]
fn piece(block: usize, view: Color, c: Color, k: Kind, seen: u8) -> u32 {
    let plane = if k == Kind::King { 5 } else { (c != view) as usize * 6 + k.idx() };
    ((block + plane) * 64 + seen as usize) as u32
}

#[inline]
fn verdict(v: usize, view: Color, c: Color, k: Kind, seen: u8) -> u32 {
    (VERDICTS + ((v * 2 + (c != view) as usize) * 5 + k.idx()) * 64 + seen as usize) as u32
}

/// A side's view of all pawns: their numbers, rising, and which of them are passed.
struct Pawns {
    all: [u8; 16],
    n: usize,
    set: [u64; 2],
    passed: [u64; 2],
}

impl Pawns {
    fn of(board: &Board, view: Color) -> Self {
        let f = flip(board, view);
        let mut p = Pawns { all: [0; 16], n: 0, set: [0; 2], passed: [0; 2] };
        for (side, c) in [view, !view].into_iter().enumerate() {
            for sq in Squares(board.bb(c, Kind::Pawn)) {
                p.set[side] |= 1 << (sq.0 ^ f);
            }
        }
        for side in 0..2 {
            // Files a rival pawn guards, from its rank on towards where it came from.
            let mut held = p.set[1 - side];
            held |= held << 1 & !0x0101_0101_0101_0101 | held >> 1 & !0x8080_8080_8080_8080;
            for by in [8, 16, 32] {
                held |= if side == 0 { held >> by } else { held << by };
            }
            let below = if side == 0 { held >> 8 } else { held << 8 };
            p.passed[side] = p.set[side] & !below;
            for sq in Squares(p.set[side]) {
                p.all[p.n] = (side * 48) as u8 + sq.0 - 8;
                p.n += 1;
            }
        }
        p
    }

    /// The rows on here and not in `other`.
    fn unlike(&self, other: &Pawns, out: &mut impl FnMut(u32)) {
        let all = &self.all[..self.n];
        let bit = |set: &[u64; 2], p: u8| set[p as usize / 48] >> (p % 48 + 8) & 1 != 0;
        for (i, &p) in all.iter().enumerate() {
            let known = bit(&other.set, p);
            for &q in &all[i + 1..] {
                let x = PAWN_PAIRS[p as usize][q as usize];
                if x != NONE && !(known && bit(&other.set, q)) {
                    out((PAWNS + x as usize) as u32);
                }
            }
            if bit(&self.passed, p) && !bit(&other.passed, p) {
                out((PASSED + p as usize) as u32);
            }
        }
    }
}

fn material(board: &Board, view: Color, out: &mut impl FnMut(u32)) {
    let mut add = |x: usize| out(x as u32);
    add(MATERIAL + sign(board, view) * 54 + sign(board, !view));
    let count = |c| board.bb(c, Kind::Pawn).count_ones() as usize;
    add(MATERIAL + 2_916 + count(view) * 9 + count(!view));
    let [a, b] = Color::ALL.map(|c| board.bb(c, Kind::Bishop));
    if a.count_ones() == 1 && b.count_ones() == 1 && (a & DARK == 0) != (b & DARK == 0) {
        add(MATERIAL + 2_997);
    }
}

/// Every row that is on for `view`, table by table.
pub fn list(board: &Board, view: Color, out: &mut Vec<u32>) {
    let flip =
        if view == Color::White { 0 } else { 56 } ^ if mirrored(board, view) { 7 } else { 0 };
    pairs::list(board, view, out);
    out.iter_mut().for_each(|f| *f += PAIRS as u32);
    let mut add = |f: usize| out.push(f as u32);

    let block = (king_slot(board, view) * 4 + class(board, view)) * 11;
    let judged = verdicts(board);
    for sq in Squares(board.occ()) {
        let Some((c, k)) = board.piece_at(sq) else { continue };
        let (other, seen) = ((c != view) as usize, sq.idx() ^ flip);
        let plane = if k == Kind::King { 5 } else { other * 6 + k.idx() };
        add((block + plane) * 64 + seen);
        for (v, pieces) in judged[c.idx()].iter().enumerate() {
            if pieces >> sq.idx() & 1 != 0 {
                add(VERDICTS + ((v * 2 + other) * 5 + k.idx()) * 64 + seen);
            }
        }
    }

    let pawns = |c: Color| Squares(board.bb(c, Kind::Pawn)).map(move |sq| sq.idx() ^ flip);
    let mut all: Vec<usize> = pawns(view).map(|s| s - 8).collect();
    all.extend(pawns(!view).map(|s| s + 40));
    all.sort_unstable();
    for (i, &p) in all.iter().enumerate() {
        for &q in &all[i + 1..] {
            if PAWN_PAIRS[p][q] != NONE {
                add(PAWNS + PAWN_PAIRS[p][q] as usize);
            }
        }
        let ahead = |q: usize| if p < 48 { q % 48 / 8 > p / 8 } else { q / 8 < p % 48 / 8 };
        let stopped =
            all.iter().any(|&q| q / 48 != p / 48 && ahead(q) && (q % 8).abs_diff(p % 8) < 2);
        if !stopped {
            add(PASSED + p);
        }
    }

    add(MATERIAL + sign(board, view) * 54 + sign(board, !view));
    let count = |c| board.bb(c, Kind::Pawn).count_ones() as usize;
    add(MATERIAL + 2_916 + count(view) * 9 + count(!view));
    let [a, b] = Color::ALL.map(|c| board.bb(c, Kind::Bishop));
    if a.count_ones() == 1 && b.count_ones() == 1 && (a & DARK == 0) != (b & DARK == 0) {
        add(MATERIAL + 2_997);
    }
}

fn boards(path: &str) -> Result<Vec<Board>, String> {
    let text = std::fs::read_to_string(path).map_err(|e| format!("{path}: {e}"))?;
    text.lines().map(|l| Board::from_fen(l.split('|').next().unwrap_or(""))).collect()
}

/// Prints the sorted rows of every position of a file, White's view then Black's.
pub fn print(path: &str) -> Result<(), String> {
    let mut rows = Vec::new();
    for board in boards(path)? {
        let sides = Color::ALL.map(|view| {
            list(&board, view, &mut rows);
            rows.sort_unstable();
            rows.iter().map(u32::to_string).collect::<Vec<_>>().join(" ")
        });
        println!("{}", sides.join(";"));
    }
    Ok(())
}

/// Rows on, and rows changed by a legal move, for each table; and how often each class comes up.
pub fn measure(path: &str) -> Result<(), String> {
    const FROM: [usize; 7] = [0, PAIRS, VERDICTS, PAWNS, PASSED, MATERIAL, ROWS];
    let table = |f: u32| FROM.iter().rposition(|&x| x <= f as usize).unwrap_or(0);
    let (mut on, mut changed, mut classes) = ([0; 7], [0; 7], [0; 4]);
    let (mut n, mut moves, mut moved_block) = (0, 0, 0);
    let (mut now, mut then) = (Vec::new(), Vec::new());
    for board in boards(path)? {
        for view in Color::ALL {
            list(&board, view, &mut now);
            now.iter().for_each(|&f| on[table(f)] += 1);
            classes[class(&board, view)] += 1;
            n += 1;
            for &m in board.legal_moves().iter() {
                let mut next = board;
                next.make_move(m);
                moves += 1;
                if (king_slot(&next, view), class(&next, view), mirrored(&next, view))
                    != (king_slot(&board, view), class(&board, view), mirrored(&board, view))
                {
                    moved_block += 1;
                    continue;
                }
                list(&next, view, &mut then);
                now.iter().filter(|f| !then.contains(f)).for_each(|&f| changed[table(f)] += 1);
                then.iter().filter(|f| !now.contains(f)).for_each(|&f| changed[table(f)] += 1);
            }
        }
    }
    println!("{:14} {:>8} {:>8} {:>8}", "table", "rows", "on", "changed");
    for (i, name) in ["pieces", "attack pairs", "verdicts", "pawn pairs", "passed", "material"]
        .iter()
        .enumerate()
    {
        let (a, b) = (on[i] as f64 / n as f64, changed[i] as f64 / (moves - moved_block) as f64);
        println!("{name:14} {:8} {a:8.2} {b:8.2}", FROM[i + 1] - FROM[i]);
    }
    println!("classes: {:?} %", classes.map(|c| c * 100 / n));
    println!(
        "moves to another block of piece rows: {:.1}%",
        100.0 * moved_block as f64 / moves as f64
    );
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn tables_have_the_sizes_they_claim() {
        assert_eq!(pairs::rows(), VERDICTS - PAIRS);
        assert_eq!(PAWN_PAIRS.iter().flatten().filter(|&&x| x != NONE).count(), PASSED - PAWNS);
        assert_eq!(ROWS, 150_210);
    }

    #[test]
    fn verdicts_of_known_positions() {
        let of = |fen: &str| verdicts(&Board::from_fen(fen).unwrap());
        // A pawn attacks a protected knight: lost. The pawn, attacked by nobody, is fine.
        let v = of("4k3/8/3p4/4N3/3P4/8/8/4K3 w - - 0 1");
        assert_eq!(v, [[Square(36).bb(), 0], [0, 0]]);
        // Two rooks face each other, White's protected by its king and Black's by nobody.
        let v = of("3rk3/8/8/8/8/8/8/3RK3 w - - 0 1");
        assert_eq!(v, [[0, Square(3).bb()], [0, Square(59).bb()]]);
        let v = of("3r2k1/8/8/8/8/8/8/3RK3 w - - 0 1");
        assert_eq!(v, [[0, Square(3).bb()], [Square(59).bb(), 0]]);
    }

    #[test]
    fn changes_lead_from_one_list_to_the_next() {
        let (mut seed, mut change) = (7u64, Change::default());
        let (mut rows, mut want) = (Vec::new(), Vec::new());
        for _ in 0..60 {
            let mut board = Board::startpos();
            for _ in 0..200 {
                let moves = board.legal_moves();
                if moves.is_empty() {
                    break;
                }
                seed ^= seed << 13;
                seed ^= seed >> 7;
                seed ^= seed << 17;
                let old = board;
                board.make_move(moves[seed as usize % moves.len()]);
                change.between(&old, &board);
                for view in Color::ALL {
                    list(&old, view, &mut rows);
                    let (mut gone, mut come) = (Vec::new(), Vec::new());
                    if !change.rows(&old, &board, view, |x| gone.push(x), |x| come.push(x)) {
                        continue;
                    }
                    for x in gone {
                        let at = rows.iter().position(|&r| r == x).expect("it was on");
                        rows.swap_remove(at);
                    }
                    rows.extend(come);
                    list(&board, view, &mut want);
                    rows.sort_unstable();
                    want.sort_unstable();
                    assert_eq!(rows, want, "{}", board.fen());
                }
            }
        }
    }

    #[test]
    fn both_sides_see_a_turned_board_alike() {
        let a = "r2q1rk1/1b2bppp/p3pn2/1p1pN3/3P1B2/P1NB4/1PP2PPP/R2QR1K1 w - - 2 13";
        let b = "r2qr1k1/1pp2ppp/p1nb4/3p1b2/1P1Pn3/P3PN2/1B2BPPP/R2Q1RK1 b - - 2 13";
        let (a, b) = (Board::from_fen(a).unwrap(), Board::from_fen(b).unwrap());
        let (mut x, mut y) = (Vec::new(), Vec::new());
        for view in Color::ALL {
            list(&a, view, &mut x);
            list(&b, !view, &mut y);
            x.sort_unstable();
            y.sort_unstable();
            assert_eq!(x, y);
            assert!(x.windows(2).all(|w| w[0] < w[1]) && (x[x.len() - 1] as usize) < ROWS);
        }
    }
}
