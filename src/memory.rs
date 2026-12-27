//! Memory for the big tables and the network: untouched pages cost nothing, and the built-in
//! network is read where the program file already is instead of being copied.
use crate::nnue::Aligned;
use std::alloc::{alloc_zeroed, handle_alloc_error, Layout};

/// Types for which all bytes zero is a valid value.
///
/// # Safety
/// Only for types where that holds.
pub unsafe trait Zero {}
// SAFETY: plain numbers, and arrays of them.
unsafe impl Zero for i16 {}
unsafe impl Zero for u64 {}
unsafe impl Zero for [i16; 2] {}

/// `n` zeros. The system hands out big blocks already blank, so nothing is written here and
/// memory is only taken as it is first used. On Linux a big block also asks for 2 MB pages:
/// with 4 KB pages, most reads of a large table must also look up where its page is.
pub fn zeros<T: Zero>(n: usize) -> Vec<T> {
    let layout = Layout::array::<T>(n).expect("a table fits in memory");
    if layout.size() == 0 {
        return Vec::new();
    }
    // SAFETY: the block has the layout a `Vec` of `n` would have, and blank values are valid.
    #[allow(unused_mut)]
    let mut v = unsafe {
        let p = alloc_zeroed(layout);
        if p.is_null() {
            handle_alloc_error(layout);
        }
        Vec::from_raw_parts(p.cast::<T>(), n, n)
    };
    big_pages(v.as_ptr() as usize, layout.size());
    // Test only: every page is taken now instead of during the search.
    for i in (0..layout.size()).step_by(4096) {
        // SAFETY: inside the block, and it stays blank.
        unsafe { v.as_mut_ptr().cast::<u8>().add(i).write_volatile(0) };
    }
    v
}

/// Blank memory starting on a cache line. Asking the system for that directly makes it write
/// the zeros itself on some systems, so a little more is taken and its start skipped.
pub struct Lines<T> {
    at: *const T,
    len: usize,
    _own: Vec<u64>,
}

// SAFETY: a plain shared slice.
unsafe impl<T: Sync> Send for Lines<T> {}
unsafe impl<T: Sync> Sync for Lines<T> {}

impl<T: Zero> Lines<T> {
    pub fn zeros(len: usize) -> Self {
        let bytes = len.checked_mul(size_of::<T>()).expect("a table fits in memory");
        assert!(align_of::<T>() <= 64);
        let own = zeros::<u64>(bytes.div_ceil(8) + 8);
        let at = (own.as_ptr() as usize).next_multiple_of(64) as *const T;
        Lines { at, len, _own: own }
    }
}

impl<T> std::ops::Deref for Lines<T> {
    type Target = [T];
    #[inline]
    fn deref(&self) -> &[T] {
        // SAFETY: `len` blank values lie inside the block we own.
        unsafe { std::slice::from_raw_parts(self.at, self.len) }
    }
}

/// Asks for 2 MB pages for the whole ones inside this block.
#[allow(unused_variables)]
fn big_pages(from: usize, bytes: usize) {
    #[cfg(target_os = "linux")]
    {
        extern "C" {
            fn madvise(at: *mut std::ffi::c_void, len: usize, advice: i32) -> i32;
        }
        const HUGE: usize = 2 << 20;
        const MADV_HUGEPAGE: i32 = 14;
        let (start, end) = (from.next_multiple_of(HUGE), (from + bytes) / HUGE * HUGE);
        if start < end {
            // SAFETY: whole pages inside our own block; the advice changes no contents.
            unsafe { madvise(start as *mut _, end - start, MADV_HUGEPAGE) };
        }
    }
}

/// Weights that are either our own or part of the program file.
pub struct Weights {
    at: *const i16,
    len: usize,
    own: Option<Aligned>,
}

// SAFETY: never written after it is made.
unsafe impl Send for Weights {}
unsafe impl Sync for Weights {}

impl Weights {
    /// Numbers from little-endian bytes, copied.
    pub fn copied(bytes: &[u8]) -> Self {
        let mut own = Aligned::zeros(bytes.len() / 2);
        for (w, b) in own.iter_mut().zip(bytes.as_chunks::<2>().0) {
            *w = i16::from_le_bytes(*b);
        }
        own.into()
    }

    /// The same without a copy, where the bytes lie as the processor wants them.
    pub fn borrowed(bytes: &'static [u8]) -> Self {
        if cfg!(target_os = "linux")
            || cfg!(target_endian = "big")
            || !(bytes.as_ptr() as usize).is_multiple_of(64)
        {
            return Self::copied(bytes);
        }
        Weights { at: bytes.as_ptr().cast(), len: bytes.len() / 2, own: None }
    }
}

impl std::ops::Deref for Weights {
    type Target = [i16];
    #[inline]
    fn deref(&self) -> &[i16] {
        // SAFETY: points into `own`, whose block does not move with it, or into the program.
        unsafe { std::slice::from_raw_parts(self.at, self.len) }
    }
}

impl From<Aligned> for Weights {
    fn from(own: Aligned) -> Self {
        Weights { at: own.as_ptr(), len: own.len(), own: Some(own) }
    }
}

impl From<Vec<i16>> for Weights {
    fn from(v: Vec<i16>) -> Self {
        Aligned::from(v).into()
    }
}

impl Default for Weights {
    fn default() -> Self {
        Aligned::default().into()
    }
}

impl Clone for Weights {
    fn clone(&self) -> Self {
        match &self.own {
            Some(own) => own.clone().into(),
            None => Weights { at: self.at, len: self.len, own: None },
        }
    }
}

impl PartialEq for Weights {
    fn eq(&self, other: &Self) -> bool {
        **self == **other
    }
}

impl std::fmt::Debug for Weights {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
        write!(f, "{} weights", self.len)
    }
}

/// A network file inside the program, placed so that its weights start on a cache line.
#[repr(C, align(64))]
pub struct Embedded<const PAD: usize, const N: usize> {
    pub pad: [u8; PAD],
    pub bytes: [u8; N],
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn borrowed_weights_match_copied_ones() {
        static E: Embedded<0, 256> = Embedded { pad: [], bytes: [7; 256] };
        let (a, b) = (Weights::borrowed(&E.bytes), Weights::copied(&E.bytes));
        assert!(a.own.is_none() && b.own.is_some());
        assert_eq!(a, b);
        assert_eq!(b.clone(), a);
        assert_eq!(Weights::borrowed(&E.bytes[2..]).own.is_some(), true);
    }

    #[test]
    fn zeros_are_zero() {
        assert!(zeros::<i16>(5_000_000).iter().all(|&x| x == 0));
        assert!(zeros::<u64>(0).is_empty());
    }
}
