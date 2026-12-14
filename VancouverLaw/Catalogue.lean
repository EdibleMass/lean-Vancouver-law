/-!
# VancouverLaw.Catalogue

The City's list of consolidated by-laws, as data. An entry is a by-law
number, the title as the City's list prints it, and a category. The
category is this project's own grouping of the titles (see
`tools/catalogue.py`), not a classification made by the City.

The theorems about a particular list are generated into
`VancouverLaw/Gen/Catalogue.lean` and proved by `decide +kernel`.
-/

namespace VancouverLaw

structure Entry where
  number : Nat
  title : String
  category : String

/-- The by-law numbers that occur more than once, one per extra occurrence. -/
def dupNumbers : List Entry → List Nat
  | [] => []
  | e :: rest =>
    if rest.any fun f => f.number == e.number then e.number :: dupNumbers rest
    else dupNumbers rest

def countCategory (es : List Entry) (c : String) : Nat :=
  (es.filter fun e => e.category == c).length

def lowestNumber : List Entry → Nat
  | [] => 0
  | e :: rest => rest.foldl (fun m f => if f.number < m then f.number else m) e.number

def highestNumber (es : List Entry) : Nat :=
  es.foldl (fun m f => if m < f.number then f.number else m) 0

/-- The title the list prints for a by-law number, if the number is on the list. -/
def titleOf : List Entry → Nat → Option String
  | [], _ => none
  | e :: rest, n =>
    match Nat.beq e.number n with
    | true => some e.title
    | false => titleOf rest n

end VancouverLaw
