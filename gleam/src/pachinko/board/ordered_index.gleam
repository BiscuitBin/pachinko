//// An index that is read from its front: entries ordered by a number, and by a
//// second value where the number is the same.
////
//// Erlang's `gb_trees` does the work. It compares integers of any size as
//// numbers, and strings byte by byte. Each call costs a logarithm of the size,
//// averaged over many calls, because an insert now and then rebuilds a part of
//// the tree. `to_list` walks it all, and `take_due` what it takes.

import gleam/bool
import gleam/list

/// `place` is what comes second in the order.
pub opaque type OrderedIndex(place, entry) {
  OrderedIndex(tree: Tree(place, entry))
}

type Tree(place, entry)

@external(erlang, "gb_trees", "empty")
fn empty() -> Tree(place, entry)

@external(erlang, "gb_trees", "is_empty")
fn is_empty(tree: Tree(place, entry)) -> Bool

@external(erlang, "gb_trees", "insert")
fn tree_insert(
  at: #(Int, place),
  entry: entry,
  tree: Tree(place, entry),
) -> Tree(place, entry)

@external(erlang, "gb_trees", "delete")
fn tree_delete(
  at: #(Int, place),
  tree: Tree(place, entry),
) -> Tree(place, entry)

@external(erlang, "gb_trees", "smallest")
fn smallest(tree: Tree(place, entry)) -> #(#(Int, place), entry)

@external(erlang, "gb_trees", "take_smallest")
fn take_smallest(
  tree: Tree(place, entry),
) -> #(#(Int, place), entry, Tree(place, entry))

@external(erlang, "gb_trees", "to_list")
fn tree_to_list(tree: Tree(place, entry)) -> List(#(#(Int, place), entry))

pub fn new() -> OrderedIndex(place, entry) {
  OrderedIndex(tree: empty())
}

/// Crashes if there is an entry at the place.
pub fn insert(
  index index: OrderedIndex(place, entry),
  at at: #(Int, place),
  entry entry: entry,
) -> OrderedIndex(place, entry) {
  OrderedIndex(tree: tree_insert(at, entry, index.tree))
}

/// Crashes if there is no entry at the place.
pub fn delete(
  index index: OrderedIndex(place, entry),
  at at: #(Int, place),
) -> OrderedIndex(place, entry) {
  OrderedIndex(tree: tree_delete(at, index.tree))
}

pub fn first(index: OrderedIndex(place, entry)) -> Result(entry, Nil) {
  use <- bool.guard(when: is_empty(index.tree), return: Error(Nil))
  Ok(smallest(index.tree).1)
}

/// Takes the entries whose number is at most `now`, and gives them in order.
pub fn take_due(
  index index: OrderedIndex(place, entry),
  now now: Int,
) -> #(List(entry), OrderedIndex(place, entry)) {
  let #(due, tree) = take_due_from(tree: index.tree, now:, due: [])
  #(due, OrderedIndex(tree:))
}

/// `due` is what was taken so far, newest first.
fn take_due_from(
  tree tree: Tree(place, entry),
  now now: Int,
  due due: List(entry),
) -> #(List(entry), Tree(place, entry)) {
  let is_done = is_empty(tree) || smallest(tree).0.0 > now
  use <- bool.lazy_guard(when: is_done, return: fn() {
    #(list.reverse(due), tree)
  })
  let #(_, entry, tree) = take_smallest(tree)
  take_due_from(tree:, now:, due: [entry, ..due])
}

/// All entries with their places, in order.
pub fn to_list(
  index: OrderedIndex(place, entry),
) -> List(#(#(Int, place), entry)) {
  tree_to_list(index.tree)
}
