//! Fixture that breaks each `just public-api` rule exactly once while keeping
//! valid examples of every checked item kind silent.

use std::cell::Cell;
use std::fmt;
use std::marker::PhantomData;
use std::sync::MutexGuard;

/// Struct that is `Sync` and `Clone`, with no lifetime, but `!Send`.
///
/// ```
/// assert_eq!(1 + 1, 2);
/// ```
pub struct NotSend(PhantomData<MutexGuard<'static, ()>>);

impl Clone for NotSend {
    fn clone(&self) -> Self {
        Self(PhantomData)
    }
}

/// Struct that is `Send` and `Clone`, with no lifetime, but `!Sync`.
///
/// ```
/// assert_eq!(1 + 1, 2);
/// ```
#[derive(Clone)]
pub struct NotSync(pub Cell<u8>);

/// Struct that is `Send` and `Sync`, with no lifetime, but `!Clone`.
///
/// ```
/// assert_eq!(1 + 1, 2);
/// ```
pub struct NotClone;

/// Struct that is `Send`, `Sync`, and `Clone`, but carries a lifetime parameter.
///
/// ```
/// assert_eq!(1 + 1, 2);
/// ```
#[derive(Clone)]
pub struct HasLifetime<'a>(pub &'a str);

/// Struct that implements `std::error::Error` instead of being an enum.
///
/// ```
/// assert_eq!(1 + 1, 2);
/// ```
#[derive(Clone, Debug)]
pub struct StructError;

impl fmt::Display for StructError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("struct error")
    }
}

impl std::error::Error for StructError {}

/// Valid error enum with an asserting doc example (must not fire).
///
/// ```
/// assert_eq!(1 + 1, 2);
/// ```
#[derive(Clone, Debug)]
pub enum ValidError {
    /// One variant.
    Broken,
}

impl fmt::Display for ValidError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("valid error")
    }
}

impl std::error::Error for ValidError {}

impl ValidError {
    /// Valid inherent method with an asserting doc example (must not fire).
    ///
    /// ```
    /// assert_eq!(1 + 1, 2);
    /// ```
    #[must_use]
    pub const fn code(&self) -> u8 {
        1
    }
}

/// Valid public trait with an asserting doc example (must not fire).
///
/// ```
/// assert_eq!(1 + 1, 2);
/// ```
pub trait ValidTrait {
    /// Trait method with an asserting doc example (must not fire).
    ///
    /// ```
    /// assert_eq!(1 + 1, 2);
    /// ```
    fn ping(&self) -> bool;
}

/// Public function whose doc example does not assert anything.
///
/// ```
/// let _ = 1 + 1;
/// ```
pub fn missing_assertion() {}
