//! The inputs a wide network has on top of those in `inputs.rs`, numbered after them.
//!
//! **Through a piece** (41,440 rows): a bishop, rook or queen, and the second piece on one of its
//! lines, whatever stands first. Kings count as second pieces. This says pins, skewers, batteries
//! and attacks that a move of the first piece opens.
//!
//! **Kings** (8,400 rows): a king and a piece next to it, its own or the other side's.
//!
//! A piece is `side * 6 + kind`, seen from one side as in `pairs.rs`, whose rules for two pieces
//! that always see each other hold here too. Blocks follow each other by attacker (own bishop, rook,
//! queen, the other side's, own king, the other king), then target. In a block the rows go by `from`,
//! then by `to` among the squares the attacker reaches on an empty board: neighbours left out for
//! lines, and without what the rules remove.
use crate::attacks;
use crate::board::Board;
use crate::types::*;
use std::sync::LazyLock;

const PIECES: usize = 12;
/// Reaches: 0 to 2 bishop to queen, 3 to 5 the same to higher squares only, 6 king.
const REACHES: usize = 7;
const NONE: u8 = REACHES as u8;
pub const ROWS: usize = 49_840;

struct Tables {
    base: [[u32; PIECES]; PIECES],
    reach: [[u8; PIECES]; PIECES],
    offset: [[u32; 64]; REACHES + 1],
    /// The last, for pairs without a number, is empty.
    squares: [[Bitboard; 64]; REACHES + 1],
    rows: usize,
}

static TABLES: LazyLock<Tables> = LazyLock::new(|| {
    let mut t = Tables {
        base: [[0; PIECES]; PIECES],
        reach: [[NONE; PIECES]; PIECES],
        offset: [[0; 64]; REACHES + 1],
        squares: [[0; 64]; REACHES + 1],
        rows: 0,
    };
    let mut size = [0; REACHES];
    for (r, size) in size.iter_mut().enumerate() {
        for from in 0..64 {
            let sq = Square(from as u8);
            let all = match r {
                0 | 3 => attacks::bishop(sq, 0) & !attacks::king(sq),
                1 | 4 => attacks::rook(sq, 0) & !attacks::king(sq),
                2 | 5 => attacks::queen(sq, 0) & !attacks::king(sq),
                _ => attacks::king(sq),
            };
            let higher = !0 << from & !(1 << from);
            t.squares[r][from] = if (3..6).contains(&r) { all & higher } else { all };
            t.offset[r][from] = *size;
            *size += t.squares[r][from].count_ones();
        }
    }
    let mut next = 0;
    for a in [2, 3, 4, 8, 9, 10, 5, 11] {
        for b in 0..PIECES {
            let (kind, other, friends) = (a % 6, b % 6, a / 6 == b / 6);
            let r = match (kind, other) {
                (5, 5) => continue,
                (5, _) => 6,
                (k, o) if k == o && !friends && a >= 6 => continue,
                (k, o) if k == o && friends => 1 + k,
                (4, 3) => 0, // on a line the rook says it
                (4, 2) => 1, // on a diagonal the bishop says it
                (k, _) => k - 2,
            };
            t.reach[a][b] = r as u8;
            t.base[a][b] = next;
            next += size[r];
        }
    }
    t.rows = next as usize;
    t
});

impl Tables {
    /// The number of a pair, and whether it counts.
    #[inline(always)]
    fn number(&self, attacker: usize, from: usize, target: usize, to: usize) -> (u32, bool) {
        let r = self.reach[attacker][target] as usize;
        let squares = self.squares[r][from];
        let before = (squares & ((1 << to) - 1)).count_ones();
        (self.base[attacker][target] + self.offset[r][from] + before, squares >> to & 1 != 0)
    }
}

/// How many rows there are.
pub fn rows() -> usize {
    TABLES.rows
}

/// The second piece on every line of a bishop, rook or queen, and all squares up to it: nothing
/// that happens elsewhere changes the first.
#[inline]
fn second(kind: Kind, from: Square, occ: Bitboard) -> (Bitboard, Bitboard) {
    let first = attacks::piece(kind, from, occ) & occ;
    let seen = attacks::piece(kind, from, occ ^ first);
    (seen & (occ ^ first), seen)
}

fn kings(board: &Board) -> Bitboard {
    board.bb(Color::White, Kind::King) | board.bb(Color::Black, Kind::King)
}

/// The squares of the pieces that this piece makes a pair with, and those that decide it.
#[inline]
fn partners(board: &Board, kind: Kind, from: Square) -> (Bitboard, Bitboard) {
    if kind == Kind::King {
        let near = attacks::king(from);
        (near & board.occ() & !kings(board), near)
    } else {
        second(kind, from, board.occ())
    }
}

/// Attacker, from, target, to: as the board has them, pieces as `colour * 6 + kind`.
#[derive(Clone, Copy, Default)]
struct Pair([u8; 4]);

/// Pairs of fixed room: at most 26 bishops, rooks and queens with 8 lines each, and two kings.
#[derive(Clone)]
pub struct Pairs {
    items: [Pair; 256],
    len: usize,
}

impl Default for Pairs {
    fn default() -> Self {
        Pairs { items: [Pair::default(); 256], len: 0 }
    }
}

impl Pairs {
    pub fn clear(&mut self) {
        self.len = 0;
    }

    #[inline]
    fn add(&mut self, board: &Board, (c, k): (Color, Kind), from: Square, to: Bitboard) {
        for to in Squares(to) {
            if let Some((d, o)) = board.piece_at(to) {
                let piece = |c: Color, k: Kind| (c.idx() * 6 + k.idx()) as u8;
                self.items[self.len] = Pair([piece(c, k), from.0, piece(d, o), to.0]);
                self.len += 1;
            }
        }
    }

    /// The rows of these pairs for `view`, whose squares are turned by `flip`, each plus `first`.
    #[inline]
    pub fn seen(&self, view: Color, flip: u8, first: u32, mut out: impl FnMut(u32)) {
        let t = &*TABLES;
        let turn = if view == Color::White { 0 } else { 6 };
        let side = |p: u8| (p as usize + turn) % PIECES;
        // Which pairs have a number is hard to foresee, so nothing here depends on it.
        let (mut rows, mut n) = ([0; 256], 0usize);
        for Pair([by, from, on, to]) in &self.items[..self.len] {
            let (from, to) = ((from ^ flip) as usize & 63, (to ^ flip) as usize & 63);
            let (row, is) = t.number(side(*by), from, side(*on), to);
            rows[n & 255] = first + row;
            n += is as usize;
        }
        rows[..n].iter().for_each(|&row| out(row));
    }
}

const FAR: [Kind; 4] = [Kind::Bishop, Kind::Rook, Kind::Queen, Kind::King];

/// Every pair of a position.
pub fn every(board: &Board, out: &mut Pairs) {
    for (c, k) in Color::ALL.into_iter().flat_map(|c| FAR.map(|k| (c, k))) {
        for from in Squares(board.bb(c, k)) {
            out.add(board, (c, k), from, partners(board, k, from).0);
        }
    }
}

/// The pairs that a move took away and those it made.
pub fn changes(old: &Board, new: &Board, gone: &mut Pairs, come: &mut Pairs) {
    let mut moved = 0;
    for (c, k) in Color::ALL.into_iter().flat_map(|c| Kind::ALL.map(|k| (c, k))) {
        moved |= old.bb(c, k) ^ new.bb(c, k);
    }
    for (c, k) in Color::ALL.into_iter().flat_map(|c| FAR.map(|k| (c, k))) {
        let (was, is) = (old.bb(c, k), new.bb(c, k));
        for from in Squares(was & !is) {
            gone.add(old, (c, k), from, partners(old, k, from).0);
        }
        for from in Squares(is & !was) {
            come.add(new, (c, k), from, partners(new, k, from).0);
        }
        for from in Squares(was & is) {
            let (a, decides) = partners(old, k, from);
            if decides & moved == 0 {
                continue;
            }
            let b = partners(new, k, from).0;
            let same = a & b & !moved;
            gone.add(old, (c, k), from, a & !same);
            come.add(new, (c, k), from, b & !same);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_number_is_used_once() {
        assert_eq!(rows(), ROWS);
        let (t, mut seen) = (&*TABLES, vec![false; rows()]);
        for (a, b) in (0..PIECES).flat_map(|a| (0..PIECES).map(move |b| (a, b))) {
            for (from, to) in (0..64).flat_map(|f| (0..64).map(move |t| (f, t))) {
                let (i, is) = t.number(a, from, b, to);
                if is {
                    assert!(!std::mem::replace(&mut seen[i as usize], true), "{a} {from} {b} {to}");
                }
            }
        }
        assert!(seen.iter().all(|&s| s));
    }

    #[test]
    fn a_pin_is_seen() {
        // Rook e1 sees the king behind the knight; each king has nothing beside it but that rook.
        let board = Board::from_fen("4k3/8/8/4n3/8/8/8/K3R3 w - - 0 1").unwrap();
        let mut pairs = Pairs::default();
        every(&board, &mut pairs);
        assert_eq!(pairs.len, 1);
        assert_eq!(pairs.items[0].0, [3, 4, 11, 60]);
    }
}
