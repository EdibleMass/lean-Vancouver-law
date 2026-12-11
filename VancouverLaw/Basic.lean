/-!
# VancouverLaw.Basic

Core types and checks for the structural audit of City of Vancouver law.
Core Lean only: no Mathlib, no `sorry`, no added axioms, no `native_decide`.

## What is data, what is proved

An instrument (the Vancouver Charter, or one by-law) is encoded as plain
Lean values: its sections, the subdivisions under each section, its
defined terms, and the cross-references found in its text. Those values
are written by a generator (`tools/`), which is ordinary, unverified
Python. Nothing in this file can tell whether the generator read the
source correctly.

What Lean adds is narrow and exact. For the encoded values, the kernel
checks:

* every reference the generator marked *resolved* really does name a
  section (and, where it cites one, a subdivision) that is in the
  encoded section list (`allResolve`, sound by `resolvesIn_sound`);
* every reference the generator marked *dangling* really does name
  something that is nowhere in the encoded list (`allNoSection`,
  `allNoSub`, sound by `noSection_sound` and `noSub_sound`). These are
  full scans, so the absence is proved, not inferred from a position.

A resolved reference carries the position of its target, so the kernel
does one lookup and one comparison for it instead of a search. The
position is an untrusted hint: a wrong position makes the check return
`false` and the theorem fail to compile. It can never make a missing
target look present.

## Why numbers appear next to strings

Comparing two strings is expensive for the kernel: each comparison
re-encodes both strings to bytes. So every check that has to compare
one label against many others first compares a number computed from each
label (`num`), and compares the strings themselves only when the numbers
agree. The numbers are computed by the kernel from the strings, inside
the same check; nothing about them is taken on trust, and the soundness
theorems below are stated in terms of the strings alone.

A dangling reference is called a *fault in the encoded text*. It is a
statement about these values, not about the law.
-/

namespace VancouverLaw

/-- One section of an instrument.

* `ctx` is `"body"` for the main body, or the name of a schedule.
  Schedules restart their numbering, so a section is identified by
  the pair (`ctx`, `label`), never by the label alone.
* `label` is the section number as printed, for example `"306"` or
  `"2.1"` or `"193D"`.
* `placeholder` is true when the encoded section carries no operative
  text, only a bracketed note such as `[Repealed 2014-19-137.]` or
  `[Not in force.]`.
* `subs` are the subdivision paths printed under the section, each
  written from the section down, for example `"(1)"`, `"(1)(a)"`,
  `"(1)(a)(ii)"`.
* `dead` are the paths among `subs` that are themselves only such a
  note. -/
structure Sec where
  ctx : String
  label : String
  placeholder : Bool
  subs : List String
  dead : List String

/-- One cross-reference found in the text.

* `site` names the provision the reference sits in.
* `ctx`, `label` name the target section; `sub` is the cited
  subdivision path, or `""` when the reference names a whole section.
* `blk`, `off` are the claimed position of the target: block `blk` of
  the section table, entry `off` of that block. `subPos` is the claimed
  position of `sub` in that section's `subs`. All three are hints for
  the checker and are ignored for dangling references. -/
structure Ref where
  site : String
  ctx : String
  label : String
  sub : String
  blk : Nat
  off : Nat
  subPos : Nat

/-- One defined term: the term as printed, the provision that defines
    it, and the scope its lead-in states. -/
structure Def where
  term : String
  site : String
  scope : String

/-- The element at a position, by structural recursion. Written here,
    rather than taken from the library, so that the kernel unfolds a
    definition with no proof terms inside it. -/
def nth? {α : Type} : List α → Nat → Option α
  | [], _ => none
  | a :: _, 0 => some a
  | _ :: as, n + 1 => nth? as n

theorem nth?_mem {α : Type} :
    ∀ {l : List α} {n : Nat} {a : α}, nth? l n = some a → a ∈ l
  | [], _, _, h => nomatch h
  | b :: _, 0, a, h => by
      have hb : b = a := Option.some.inj h
      exact hb ▸ List.Mem.head _
  | _ :: as, n + 1, _, h => List.Mem.tail _ (nth?_mem (l := as) (n := n) h)

/-! ## Small Boolean and list facts

Proved here by cases and induction rather than taken from the library,
whose versions go through `simp` and so depend on `propext`. With these,
no theorem in this project depends on any axiom. -/

theorem and_true {a b : Bool} (h : (a && b) = true) : a = true ∧ b = true := by
  cases a <;> cases b <;> first | exact ⟨rfl, rfl⟩ | cases h

theorem true_and_true {a b : Bool} (ha : a = true) (hb : b = true) :
    (a && b) = true := by
  rw [ha, hb]; rfl

theorem or_true {a b : Bool} (h : (a || b) = true) : a = true ∨ b = true := by
  cases a <;> cases b <;> first | exact Or.inl rfl | exact Or.inr rfl | cases h

theorem not_true {a : Bool} (h : (!a) = true) : a = false := by
  cases a <;> first | rfl | cases h

theorem str_beq_self (a : String) : (a == a) = true := decide_eq_true rfl

theorem nat_beq_self : ∀ n : Nat, Nat.beq n n = true
  | 0 => rfl
  | n + 1 => nat_beq_self n

theorem all_mem {α : Type} {p : α → Bool} :
    ∀ {l : List α}, l.all p = true → ∀ a, a ∈ l → p a = true
  | [], _, _, ha => nomatch ha
  | b :: bs, h, a, ha => by
    have h' := and_true (show (p b && bs.all p) = true from h)
    cases ha with
    | head => exact h'.1
    | tail _ hm => exact all_mem h'.2 a hm

theorem any_mem {α : Type} {p : α → Bool} :
    ∀ {l : List α}, l.any p = true → ∃ a, a ∈ l ∧ p a = true
  | [], h => nomatch h
  | b :: bs, h => by
    cases or_true (show (p b || bs.any p) = true from h) with
    | inl hb => exact ⟨b, List.Mem.head _, hb⟩
    | inr hr =>
      have ⟨a, ha, hpa⟩ := any_mem hr
      exact ⟨a, List.Mem.tail _ ha, hpa⟩

theorem any_of_mem {α : Type} {p : α → Bool} :
    ∀ {l : List α} {a : α}, a ∈ l → p a = true → l.any p = true
  | _ :: bs, a, List.Mem.head _, hp => by
    show (p a || bs.any p) = true
    rw [hp]; rfl
  | b :: bs, _, List.Mem.tail _ hm, hp => by
    show (p b || bs.any p) = true
    rw [any_of_mem hm hp]
    cases p b <;> rfl

theorem all_append_true {α : Type} {p : α → Bool} :
    ∀ {a b : List α}, a.all p = true → b.all p = true → (a ++ b).all p = true
  | [], _, _, hb => hb
  | x :: xs, b, ha, hb => by
    have h' := and_true (show (p x && xs.all p) = true from ha)
    show (p x && (xs ++ b).all p) = true
    exact true_and_true h'.1 (all_append_true h'.2 hb)

theorem mem_app_left {α : Type} {a : α} :
    ∀ {l : List α} (r : List α), a ∈ l → a ∈ l ++ r
  | _ :: l, r, List.Mem.head _ => show a ∈ a :: (l ++ r) from List.Mem.head _
  | b :: l, r, List.Mem.tail _ h => show a ∈ b :: (l ++ r) from List.Mem.tail _ (mem_app_left r h)

theorem mem_app_right {α : Type} {a : α} :
    ∀ (l : List α) {r : List α}, a ∈ r → a ∈ l ++ r
  | [], _, h => h
  | b :: l, r, h => show a ∈ b :: (l ++ r) from List.Mem.tail _ (mem_app_right l h)

/-- Is this string in the list? -/
def hasStr (l : List String) (x : String) : Bool :=
  l.any fun y => y == x

theorem hasStr_of_mem {l : List String} {x : String} (h : x ∈ l) :
    hasStr l x = true :=
  any_of_mem h (str_beq_self x)

theorem mem_of_hasStr {l : List String} {x : String} (h : hasStr l x = true) : x ∈ l :=
  have ⟨_, hy, he⟩ := any_mem h
  eq_of_beq he ▸ hy

/-- Does this section have this context and label? The label is
    compared first: it is what usually differs. -/
def Sec.named (s : Sec) (ctx label : String) : Bool :=
  s.label == label && s.ctx == ctx

theorem Sec.named_iff {s : Sec} {ctx label : String} :
    s.named ctx label = true ↔ s.ctx = ctx ∧ s.label = label := by
  unfold Sec.named
  constructor
  · intro h
    have h' := and_true h
    exact ⟨eq_of_beq h'.2, eq_of_beq h'.1⟩
  · intro h
    exact true_and_true (h.2 ▸ str_beq_self _) (h.1 ▸ str_beq_self _)

/-! ## The section table

The sections of an instrument are stored in blocks, in document order,
so that the kernel reaches any one of them in a few steps. `flat` is the
plain list of sections; every statement below is about that list. -/

def flat : List (List Sec) → List Sec
  | [] => []
  | b :: rest => b ++ flat rest

theorem mem_flat {s : Sec} {b : List Sec} :
    ∀ {t : List (List Sec)}, b ∈ t → s ∈ b → s ∈ flat t
  | _ :: rest, List.Mem.head _, hs => show s ∈ b ++ flat rest from mem_app_left (flat rest) hs
  | c :: rest, List.Mem.tail _ hb, hs => show s ∈ c ++ flat rest from mem_app_right c (mem_flat hb hs)

/-! ## Counts -/

/-- How many sections are only a note. -/
def countPlaceholders : List Sec → Nat
  | [] => 0
  | s :: rest =>
    match s.placeholder with
    | true => countPlaceholders rest + 1
    | false => countPlaceholders rest

/-- How many subdivision paths are printed, over all sections. -/
def countSubs : List Sec → Nat
  | [] => 0
  | s :: rest => s.subs.length + countSubs rest

/-- How many subdivision paths are only a note, over all sections. -/
def countDead : List Sec → Nat
  | [] => 0
  | s :: rest => s.dead.length + countDead rest

/-! ## Numbers computed from strings

Used only to decide which strings are worth comparing. Equal strings
have equal numbers because `num` is a function; nothing else about it
is relied on. -/

def natsOf : List UInt8 → List Nat
  | [] => []
  | b :: bs => b.toNat :: natsOf bs

/-- The UTF-8 bytes of a string, as numbers. -/
def bytes (s : String) : List Nat := natsOf s.toByteArray.data.toList

def numOf : List Nat → Nat → Nat
  | [], n => n
  | b :: bs, n => numOf bs (n * 256 + b)

/-- The bytes of a string read as one number. -/
def num (s : String) : Nat := numOf (bytes s) 0

/-- Each section with the number of its label. -/
def coded : List Sec → List (Nat × Sec)
  | [] => []
  | s :: rest => (num s.label, s) :: coded rest

theorem mem_coded {s : Sec} : ∀ {l : List Sec}, s ∈ l → (num s.label, s) ∈ coded l
  | _ :: rest, List.Mem.head _ =>
    show (num s.label, s) ∈ (num s.label, s) :: coded rest from List.Mem.head _
  | t :: rest, List.Mem.tail _ h =>
    show (num s.label, s) ∈ (num t.label, t) :: coded rest from List.Mem.tail _ (mem_coded h)

theorem coded_mem {x : Nat × Sec} : ∀ {l : List Sec}, x ∈ coded l → x.2 ∈ l
  | [], h => nomatch h
  | t :: rest, h => by
    have h' : x ∈ (num t.label, t) :: coded rest := h
    cases h' with
    | head => exact List.Mem.head _
    | tail _ hm => exact List.Mem.tail _ (coded_mem hm)

/-- The test every scan uses: numbers first, then the strings. -/
def hit (x : Nat × Sec) (n : Nat) (ctx label : String) : Bool :=
  Nat.beq x.1 n && x.2.named ctx label

theorem hit_of_named {s : Sec} {ctx label : String} (h : s.ctx = ctx ∧ s.label = label) :
    hit (num s.label, s) (num label) ctx label = true := by
  unfold hit
  exact true_and_true (h.2 ▸ nat_beq_self _) (Sec.named_iff.mpr h)

theorem named_of_hit {x : Nat × Sec} {n : Nat} {ctx label : String}
    (h : hit x n ctx label = true) : x.2.ctx = ctx ∧ x.2.label = label :=
  Sec.named_iff.mp (and_true h).2

/-! ## Resolved references -/

/-- The section at a claimed position of the table. -/
def at? (table : List (List Sec)) (blk off : Nat) : Option Sec :=
  match nth? table blk with
  | none => none
  | some b => nth? b off

theorem at?_mem {table : List (List Sec)} {blk off : Nat} {s : Sec}
    (h : at? table blk off = some s) : s ∈ flat table := by
  unfold at? at h
  cases hb : nth? table blk with
  | none => rw [hb] at h; exact nomatch h
  | some b => rw [hb] at h; exact mem_flat (nth?_mem hb) (nth?_mem h)

/-- The reference resolves at the positions it carries. -/
def Ref.resolvesIn (table : List (List Sec)) (r : Ref) : Bool :=
  match at? table r.blk r.off with
  | none => false
  | some s =>
    s.named r.ctx r.label &&
      (r.sub == "" ||
        match nth? s.subs r.subPos with
        | none => false
        | some p => p == r.sub)

/-- Every reference in the list resolves at the positions it carries. -/
def allResolve (table : List (List Sec)) (refs : List Ref) : Bool :=
  refs.all fun r => r.resolvesIn table

/-- What a successful check means: the cited section is in the list,
    and the cited subdivision, if any, is printed under it. The
    positions do not appear in the conclusion. -/
theorem resolvesIn_sound {table : List (List Sec)} {r : Ref}
    (h : r.resolvesIn table = true) :
    ∃ s, s ∈ flat table ∧ s.ctx = r.ctx ∧ s.label = r.label ∧
      (r.sub = "" ∨ r.sub ∈ s.subs) := by
  unfold Ref.resolvesIn at h
  cases hs : at? table r.blk r.off with
  | none => rw [hs] at h; exact nomatch h
  | some s =>
    rw [hs] at h
    have h' := and_true h
    have hn := Sec.named_iff.mp h'.1
    refine ⟨s, at?_mem hs, hn.1, hn.2, ?_⟩
    cases or_true h'.2 with
    | inl he => exact Or.inl (eq_of_beq he)
    | inr hp =>
      cases hq : nth? s.subs r.subPos with
      | none => rw [hq] at hp; exact nomatch hp
      | some p =>
        rw [hq] at hp
        exact Or.inr (eq_of_beq hp ▸ nth?_mem hq)

theorem allResolve_sound {table : List (List Sec)} {refs : List Ref}
    (h : allResolve table refs = true) :
    ∀ r, r ∈ refs → ∃ s, s ∈ flat table ∧ s.ctx = r.ctx ∧ s.label = r.label ∧
      (r.sub = "" ∨ r.sub ∈ s.subs) :=
  fun r hr => resolvesIn_sound (all_mem h r hr)

theorem allResolve_append {table : List (List Sec)} {a b : List Ref}
    (ha : allResolve table a = true) (hb : allResolve table b = true) :
    allResolve table (a ++ b) = true :=
  all_append_true ha hb

/-- The section at the reference's position is only a note, or the
    cited subdivision is listed in `dead`. This looks at the position
    alone; that the position holds the cited section is what
    `resolvesIn` checks. -/
def Ref.hitsPlaceholder (table : List (List Sec)) (r : Ref) : Bool :=
  match at? table r.blk r.off with
  | none => false
  | some s => s.placeholder || hasStr s.dead r.sub

/-- For a reference that resolves: its target has no operative text. -/
theorem hitsPlaceholder_sound {table : List (List Sec)} {r : Ref}
    (hr : r.resolvesIn table = true) (hp : r.hitsPlaceholder table = true) :
    ∃ s, s ∈ flat table ∧ s.ctx = r.ctx ∧ s.label = r.label ∧
      (s.placeholder = true ∨ r.sub ∈ s.dead) := by
  unfold Ref.resolvesIn at hr
  unfold Ref.hitsPlaceholder at hp
  cases hs : at? table r.blk r.off with
  | none => rw [hs] at hr; exact nomatch hr
  | some s =>
    rw [hs] at hr hp
    have hn := Sec.named_iff.mp (and_true hr).1
    refine ⟨s, at?_mem hs, hn.1, hn.2, ?_⟩
    cases or_true hp with
    | inl h => exact Or.inl h
    | inr h => exact Or.inr (mem_of_hasStr h)

/-- The references that land on a placeholder, as (site, label, sub)
    triples, in order. -/
def placeholderHits (table : List (List Sec)) : List Ref → List (String × String × String)
  | [] => []
  | r :: rest =>
    match r.hitsPlaceholder table with
    | true => (r.site, r.label, r.sub) :: placeholderHits table rest
    | false => placeholderHits table rest

theorem placeholderHits_append (table : List (List Sec)) :
    ∀ (a b : List Ref),
      placeholderHits table (a ++ b) = placeholderHits table a ++ placeholderHits table b
  | [], _ => rfl
  | r :: rest, b => by
    show (match r.hitsPlaceholder table with
          | true => (r.site, r.label, r.sub) :: placeholderHits table (rest ++ b)
          | false => placeholderHits table (rest ++ b)) =
         (match r.hitsPlaceholder table with
          | true => (r.site, r.label, r.sub) :: placeholderHits table rest
          | false => placeholderHits table rest) ++ placeholderHits table b
    rw [placeholderHits_append table rest b]
    cases r.hitsPlaceholder table <;> rfl

/-- Results for two lists of references give the result for both. -/
theorem placeholderHits_join {table : List (List Sec)} {a b : List Ref}
    {x y : List (String × String × String)}
    (ha : placeholderHits table a = x) (hb : placeholderHits table b = y) :
    placeholderHits table (a ++ b) = x ++ y := by
  rw [placeholderHits_append, ha, hb]

/-! ## Dangling references -/

/-- No section in the list has the cited context and label. A full
    scan: the positions carried by the reference are not consulted. -/
def Ref.noSection (secs : List Sec) (r : Ref) : Bool :=
  (coded secs).all fun x => !(hit x (num r.label) r.ctx r.label)

def allNoSection (secs : List Sec) (refs : List Ref) : Bool :=
  refs.all fun r => r.noSection secs

theorem noSection_sound {secs : List Sec} {r : Ref}
    (h : r.noSection secs = true) :
    ¬ ∃ s, s ∈ secs ∧ s.ctx = r.ctx ∧ s.label = r.label := by
  intro ⟨s, hs, hc, hl⟩
  have h1 := all_mem h _ (mem_coded hs)
  rw [hit_of_named ⟨hc, hl⟩] at h1
  exact nomatch h1

theorem allNoSection_sound {secs : List Sec} {refs : List Ref}
    (h : allNoSection secs refs = true) :
    ∀ r, r ∈ refs → ¬ ∃ s, s ∈ secs ∧ s.ctx = r.ctx ∧ s.label = r.label :=
  fun r hr => noSection_sound (all_mem h r hr)

theorem allNoSection_append {secs : List Sec} {a b : List Ref}
    (ha : allNoSection secs a = true) (hb : allNoSection secs b = true) :
    allNoSection secs (a ++ b) = true :=
  all_append_true ha hb

/-- The cited section is in the list, but no section with that context
    and label prints the cited subdivision. A full scan. -/
def Ref.noSub (secs : List Sec) (r : Ref) : Bool :=
  ((coded secs).any fun x => hit x (num r.label) r.ctx r.label) &&
    (coded secs).all fun x => !(hit x (num r.label) r.ctx r.label) || !(hasStr x.2.subs r.sub)

def allNoSub (secs : List Sec) (refs : List Ref) : Bool :=
  refs.all fun r => r.noSub secs

theorem noSub_sound {secs : List Sec} {r : Ref}
    (h : r.noSub secs = true) :
    (∃ s, s ∈ secs ∧ s.ctx = r.ctx ∧ s.label = r.label) ∧
    ¬ ∃ s, s ∈ secs ∧ s.ctx = r.ctx ∧ s.label = r.label ∧ r.sub ∈ s.subs := by
  unfold Ref.noSub at h
  have h' := and_true h
  constructor
  · have ⟨x, hx, hn⟩ := any_mem h'.1
    exact ⟨x.2, coded_mem hx, named_of_hit hn⟩
  · intro ⟨s, hs, hc, hl, hsub⟩
    have h1 := all_mem h'.2 _ (mem_coded hs)
    have h3 : hasStr s.subs r.sub = true := hasStr_of_mem hsub
    rw [hit_of_named ⟨hc, hl⟩, h3] at h1
    exact nomatch h1

theorem allNoSub_sound {secs : List Sec} {refs : List Ref}
    (h : allNoSub secs refs = true) :
    ∀ r, r ∈ refs →
      (∃ s, s ∈ secs ∧ s.ctx = r.ctx ∧ s.label = r.label) ∧
      ¬ ∃ s, s ∈ secs ∧ s.ctx = r.ctx ∧ s.label = r.label ∧ r.sub ∈ s.subs :=
  fun r hr => noSub_sound (all_mem h r hr)

theorem allNoSub_append {secs : List Sec} {a b : List Ref}
    (ha : allNoSub secs a = true) (hb : allNoSub secs b = true) :
    allNoSub secs (a ++ b) = true :=
  all_append_true ha hb

/-! ## Section identities -/

def dupCoded : List (Nat × Sec) → List (String × String)
  | [] => []
  | x :: rest =>
    match rest.any fun y => hit y x.1 x.2.ctx x.2.label with
    | true => (x.2.ctx, x.2.label) :: dupCoded rest
    | false => dupCoded rest

/-- The (context, label) pairs that occur again later in the list, in
    document order. An empty list means every section identity is
    unique. -/
def dupSections (secs : List Sec) : List (String × String) :=
  dupCoded (coded secs)

/-- What an empty result means, in terms of the strings alone. -/
theorem dupSections_nil_sound :
    ∀ {secs : List Sec}, dupSections secs = [] →
      secs.Pairwise fun a b => ¬ (a.ctx = b.ctx ∧ a.label = b.label)
  | [], _ => List.Pairwise.nil
  | s :: rest, h => by
    have h0 : dupCoded ((num s.label, s) :: coded rest) = [] := h
    unfold dupCoded at h0
    cases ha : (coded rest).any fun y => hit y (num s.label) s.ctx s.label with
    | true => rw [ha] at h0; exact nomatch h0
    | false =>
      rw [ha] at h0
      refine List.Pairwise.cons ?_ (dupSections_nil_sound h0)
      intro t ht hst
      have : hit (num t.label, t) (num s.label) s.ctx s.label = true :=
        hit_of_named ⟨hst.1.symm, hst.2.symm⟩
      rw [any_of_mem (mem_coded ht) this] at ha
      exact nomatch ha

/-- If no two sections share a label, the list of repeated identities
    is empty. -/
theorem dupSections_nil_of_distinct : ∀ {secs : List Sec},
    secs.Pairwise (fun a b => ¬ a.label = b.label) → dupSections secs = []
  | [], _ => rfl
  | s :: rest, h => by
    cases h with
    | cons hs hrest =>
      show dupCoded ((num s.label, s) :: coded rest) = []
      unfold dupCoded
      cases hany : (coded rest).any fun y => hit y (num s.label) s.ctx s.label with
      | false => exact dupSections_nil_of_distinct hrest
      | true =>
        have ⟨y, hy, hh⟩ := any_mem hany
        exact absurd (named_of_hit hh).2.symm (hs y.2 (coded_mem hy))

/-! ### Uniqueness in one pass

`dupSections` compares every section with every later one. For a long
instrument that is too much work for the kernel in one go. Section
labels normally start with a whole number, and those numbers normally
never go down as the instrument proceeds (`279C` is followed by `279AA`,
but nothing numbered 278 follows either). Where that holds, one pass is
enough: two sections can share a label only if they share its leading
number, so each section need only be compared with the run of sections
just before it that start with the same number.

The proof below uses one fact about `lead`: equal labels have equal
leading numbers. It does not rely on labels having any particular
shape. A label with no leading digits has leading number 0. -/

/-- Read leading decimal digits off a list of bytes. -/
def leading : List Nat → Nat → Nat
  | [], n => n
  | b :: bs, n =>
    match Nat.ble 48 b && Nat.ble b 57 with
    | true => leading bs (n * 10 + (b - 48))
    | false => n

/-- The whole number a label starts with; 0 if it starts with none. -/
def lead (s : String) : Nat := leading (bytes s) 0

/-- One pass over the sections. `c` is the leading number of the section
    just passed, and `seen` holds the labels passed so far that start
    with it. The pass fails if a leading number goes down, or if a label
    is already in `seen`. -/
def groupedFrom : Nat → List String → List Sec → Bool
  | _, _, [] => true
  | c, seen, s :: rest =>
    match Nat.blt c (lead s.label) with
    | true => groupedFrom (lead s.label) [s.label] rest
    | false =>
      match Nat.beq c (lead s.label) with
      | true => !(hasStr seen s.label) && groupedFrom c (s.label :: seen) rest
      | false => false

/-- Leading numbers never go down, and no label repeats within a run of
    equal leading numbers. -/
def grouped (secs : List Sec) : Bool := groupedFrom 0 [] secs

theorem groupedFrom_sound : ∀ {l : List Sec} {c : Nat} {seen : List String},
    groupedFrom c seen l = true →
      (∀ t, t ∈ l → c ≤ lead t.label) ∧
      (∀ t, t ∈ l → lead t.label = c → ¬ t.label ∈ seen) ∧
      l.Pairwise (fun a b => ¬ a.label = b.label)
  | [], _, _, _ => ⟨(fun _ h => nomatch h), (fun _ h => nomatch h), List.Pairwise.nil⟩
  | s :: rest, c, seen, h => by
    unfold groupedFrom at h
    cases hlt : Nat.blt c (lead s.label) with
    | true =>
      rw [hlt] at h
      have hck : c < lead s.label := Nat.le_of_ble_eq_true hlt
      have ⟨hA, hB, hC⟩ := groupedFrom_sound (l := rest) h
      refine ⟨?_, ?_, ?_⟩
      · intro t ht
        cases ht with
        | head => exact Nat.le_of_lt hck
        | tail _ hm => exact Nat.le_of_lt (Nat.lt_of_lt_of_le hck (hA t hm))
      · intro t ht he
        cases ht with
        | head => exact absurd (he ▸ hck) (Nat.lt_irrefl _)
        | tail _ hm =>
          exact absurd (he ▸ Nat.lt_of_lt_of_le hck (hA t hm)) (Nat.lt_irrefl _)
      · refine List.Pairwise.cons ?_ hC
        intro t ht hst
        exact hB t ht (hst ▸ rfl) (hst ▸ List.Mem.head _)
    | false =>
      rw [hlt] at h
      cases heq : Nat.beq c (lead s.label) with
      | false => rw [heq] at h; exact nomatch h
      | true =>
        rw [heq] at h
        have hk : c = lead s.label := Nat.eq_of_beq_eq_true heq
        have h' := and_true h
        have hns : hasStr seen s.label = false := not_true h'.1
        have ⟨hA, hB, hC⟩ := groupedFrom_sound (l := rest) h'.2
        refine ⟨?_, ?_, ?_⟩
        · intro t ht
          cases ht with
          | head => exact Nat.le_of_eq hk
          | tail _ hm => exact hA t hm
        · intro t ht he hin
          cases ht with
          | head =>
            rw [hasStr_of_mem hin] at hns
            exact nomatch hns
          | tail _ hm => exact hB t hm he (List.Mem.tail _ hin)
        · refine List.Pairwise.cons ?_ hC
          intro t ht hst
          exact hB t ht (hst ▸ hk.symm) (hst ▸ List.Mem.head _)

/-- What a successful pass means: no two sections share a label. -/
theorem grouped_sound {secs : List Sec} (h : grouped secs = true) :
    secs.Pairwise fun a b => ¬ a.label = b.label :=
  (groupedFrom_sound h).2.2

/-- So the list of repeated identities is empty. -/
theorem dupSections_nil_of_grouped {secs : List Sec} (h : grouped secs = true) :
    dupSections secs = [] :=
  dupSections_nil_of_distinct (grouped_sound h)

/-! ## Subdivision paths and defined terms -/

def codedStrs : List String → List (Nat × String)
  | [] => []
  | p :: rest => (num p, p) :: codedStrs rest

def dupStrsC : List (Nat × String) → List String
  | [] => []
  | x :: rest =>
    match rest.any fun y => Nat.beq y.1 x.1 && y.2 == x.2 with
    | true => x.2 :: dupStrsC rest
    | false => dupStrsC rest

/-- The strings that occur again later in the list, in order. -/
def dupStrs (l : List String) : List String :=
  dupStrsC (codedStrs l)

/-- The subdivision paths printed more than once under the same section,
    as (context, label, path) triples. A reference to such a path cannot
    say which of the two it means. -/
def dupSubs : List Sec → List (String × String × String)
  | [] => []
  | s :: rest => (dupStrs s.subs).map (fun p => (s.ctx, s.label, p)) ++ dupSubs rest

theorem append_assoc' {α : Type} : ∀ (a b c : List α), a ++ b ++ c = a ++ (b ++ c)
  | [], _, _ => rfl
  | x :: xs, b, c => congrArg (x :: ·) (append_assoc' xs b c)

theorem dupSubs_append : ∀ (a b : List Sec), dupSubs (a ++ b) = dupSubs a ++ dupSubs b
  | [], _ => rfl
  | s :: rest, b => by
    show (dupStrs s.subs).map (fun p => (s.ctx, s.label, p)) ++ dupSubs (rest ++ b) = _
    rw [dupSubs_append rest b]
    exact (append_assoc' _ _ _).symm

/-- Results for two blocks of sections give the result for both. -/
theorem dupSubs_join {a b : List Sec} {x y : List (String × String × String)}
    (ha : dupSubs a = x) (hb : dupSubs b = y) : dupSubs (a ++ b) = x ++ y := by
  rw [dupSubs_append, ha, hb]

theorem dupSubs_nil : dupSubs [] = [] := rfl

def codedDefs : List Def → List (Nat × Def)
  | [] => []
  | d :: rest => (num d.term, d) :: codedDefs rest

def dupDefsC : List (Nat × Def) → List (String × String)
  | [] => []
  | x :: rest =>
    match rest.any fun y => Nat.beq y.1 x.1 && (y.2.term == x.2.term && y.2.scope == x.2.scope) with
    | true => (x.2.scope, x.2.term) :: dupDefsC rest
    | false => dupDefsC rest

/-- The (scope, term) pairs defined again later in the list with the
    same stated scope. -/
def dupDefs (defs : List Def) : List (String × String) :=
  dupDefsC (codedDefs defs)

end VancouverLaw
