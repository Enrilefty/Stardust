//! Transposition table, shared between search threads without locks.
use crate::memory::{Lines, Zero};
use crate::types::Move;
use std::sync::atomic::{AtomicBool, AtomicU64, AtomicU8, Ordering::Relaxed};

#[derive(Clone, Copy, PartialEq, Eq, Debug, Default)]
pub enum Bound {
    #[default]
    None,
    Upper,
    Lower,
    Exact,
}

#[derive(Clone, Copy, Default, Debug, PartialEq)]
pub struct Entry {
    pub mv: Move,
    pub score: i16,
    pub depth: u8,
    pub bound: Bound,
}

/// An entry with its key and age in one 64-bit number, read and written in one piece, so
/// threads never see half of one. From the low end: move 16 bits, score 16, depth 7,
/// bound 2, age 5, and 18 bits of the position's hash (the bucket comes from other bits).
/// A wrong match, about one in 30,000 probes of a full table, is harmless as a move: the
/// search only tries moves it generated.
#[derive(Clone, Copy)]
struct Packed(u64);

const KEY: u32 = 46;
const AGES: u8 = 32;

impl Packed {
    fn new(key: u64, e: Entry, age: u8) -> Self {
        Packed(
            e.mv.0 as u64
                | (e.score as u16 as u64) << 16
                | (e.depth as u64) << 32
                | (e.bound as u64) << 39
                | (age as u64) << 41
                | key >> KEY << KEY,
        )
    }
    fn matches(self, key: u64) -> bool {
        ((self.0 ^ key) >> KEY == 0) & !self.empty()
    }
    fn empty(self) -> bool {
        self.0 >> 39 & 3 == 0
    }
    fn depth(self) -> i32 {
        (self.0 >> 32 & 127) as i32
    }
    fn age(self) -> u8 {
        (self.0 >> 41) as u8 & (AGES - 1)
    }
    fn entry(self) -> Entry {
        let bound = [Bound::None, Bound::Upper, Bound::Lower, Bound::Exact];
        Entry {
            mv: Move(self.0 as u16),
            score: (self.0 >> 16) as i16,
            depth: self.depth() as u8,
            bound: bound[(self.0 >> 39 & 3) as usize],
        }
    }
}

/// Eight entries filling one cache line, so a probe costs one memory access and a
/// new result can replace the least useful of eight instead of whatever was there.
#[derive(Default)]
#[repr(align(64))]
struct Bucket([AtomicU64; 8]);

pub struct Table {
    buckets: Lines<Bucket>,
    age: AtomicU8,
    /// Whether a search has begun since the table was last blank.
    used: AtomicBool,
}

// SAFETY: numbers; zero is an empty slot.
unsafe impl Zero for Bucket {}

/// Asks the processor to fetch the cache line of `x` ahead of its use.
#[inline]
pub fn prefetch<T>(x: &T) {
    let _p = x as *const T;
    #[cfg(target_arch = "aarch64")]
    unsafe {
        std::arch::asm!("prfm pldl1keep, [{0}]", in(reg) _p, options(nostack, readonly, preserves_flags));
    }
    #[cfg(target_arch = "x86_64")]
    unsafe {
        use std::arch::x86_64::{_mm_prefetch, _MM_HINT_T0};
        _mm_prefetch(_p as *const i8, _MM_HINT_T0);
    }
}

impl Table {
    pub fn new(megabytes: usize) -> Self {
        let wanted = (megabytes.max(1) * 1024 * 1024 / std::mem::size_of::<Bucket>()).max(1);
        // Largest power of two that fits.
        let size = 1usize << wanted.ilog2();
        Table { buckets: Lines::zeros(size), age: AtomicU8::new(0), used: AtomicBool::new(false) }
    }
    pub fn clear(&self) {
        if !self.used.swap(false, Relaxed) {
            return;
        }
        for s in self.buckets.iter().flat_map(|b| &b.0) {
            s.store(0, Relaxed);
        }
        self.age.store(0, Relaxed);
    }
    pub fn new_search(&self) {
        self.used.store(true, Relaxed);
        self.age.store((self.age.load(Relaxed) + 1) % AGES, Relaxed);
    }
    fn bucket(&self, key: u64) -> &Bucket {
        &self.buckets[key as usize & (self.buckets.len() - 1)]
    }
    /// Starts loading the bucket for `key`, so a probe soon after finds it in cache.
    #[inline]
    pub fn prefetch(&self, key: u64) {
        prefetch(self.bucket(key));
    }
    pub fn get(&self, key: u64) -> Option<Entry> {
        let bucket = &self.bucket(key).0;
        Self::find(bucket, key).map(|i| Packed(bucket[i].load(Relaxed)).entry())
    }
    /// The slot holding this position. Every slot is looked at: where the search would stop
    /// is anyone's guess, and a processor that guesses wrong loses more than the looking costs.
    #[inline]
    fn find(bucket: &[AtomicU64; 8], key: u64) -> Option<usize> {
        let hit = |(i, s): (usize, &AtomicU64)| (Packed(s.load(Relaxed)).matches(key) as u32) << i;
        let hits = bucket.iter().enumerate().map(hit).fold(0, |a, b| a | b);
        (hits != 0).then(|| hits.trailing_zeros() as usize)
    }
    pub fn put(&self, key: u64, mv: Move, score: i32, depth: i32, bound: Bound) {
        let (bucket, age) = (&self.bucket(key).0, self.age.load(Relaxed));
        // The slot already holding this position, else the least useful one:
        // empty first, then entries from earlier searches, then the shallowest.
        let mut mv = mv;
        let target = if let Some(i) = Self::find(bucket, key) {
            let p = Packed(bucket[i].load(Relaxed));
            if p.age() == age && bound != Bound::Exact && depth + 3 < p.depth() {
                return;
            }
            if mv.is_none() {
                mv = p.entry().mv;
            }
            i
        } else {
            // Usefulness above the slot's number, so one minimum finds the slot.
            let useful = |(i, s): (usize, &AtomicU64)| {
                let p = Packed(s.load(Relaxed));
                let current = ((p.age() == age) as u32) << 8;
                ((current + p.depth() as u32 + 1) * !p.empty() as u32) << 3 | i as u32
            };
            bucket.iter().enumerate().map(useful).fold(u32::MAX, u32::min) as usize & 7
        };
        let depth = depth.clamp(0, 127) as u8;
        bucket[target].store(
            Packed::new(key, Entry { mv, score: score as i16, depth, bound }, age).0,
            Relaxed,
        );
    }
    /// Permille of sampled slots used by this search.
    pub fn fill(&self) -> usize {
        let age = self.age.load(Relaxed);
        let slots = self.buckets.iter().take(250).flat_map(|b| &b.0);
        let (mut n, mut used) = (0, 0);
        for s in slots {
            let p = Packed(s.load(Relaxed));
            n += 1;
            used += (!p.empty() && p.age() == age) as usize;
        }
        used * 1000 / n.max(1)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn entries_survive_packing() {
        let t = Table::new(1);
        for (score, bound) in [(-31_000, Bound::Upper), (250, Bound::Exact), (0, Bound::Lower)] {
            t.put(99, Move(0x4321), score, 33, bound);
            let e = t.get(99).unwrap();
            assert_eq!((e.mv, e.score as i32, e.depth, e.bound), (Move(0x4321), score, 33, bound));
            assert!(t.get(98).is_none());
        }
    }

    #[test]
    fn buckets_keep_deep_entries() {
        let t = Table::new(1);
        let step = 1 << KEY; // keys that share a bucket
        t.put(5, Move(1), 10, 30, Bound::Exact);
        for i in 1..=16 {
            t.put(5 + i * step, Move(2), 0, 1, Bound::Lower);
        }
        assert_eq!(t.get(5).map(|e| e.depth), Some(30));
    }
}
