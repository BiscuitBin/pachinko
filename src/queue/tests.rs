//! One test per rule and guarantee of the specification, named for it. Every message goes
//! through [`Checked`], which checks the invariants after it.

mod checked;
mod invariants;
mod leases;
mod publishing;
mod timekeeping;
mod walk;
