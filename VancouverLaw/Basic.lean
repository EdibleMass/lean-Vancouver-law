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
* `repealed` is true when the encoded section is only a repeal or
  spent placeholder.
* `subs` are the subdivision paths printed under the section, each
  written from the section down, for example `"(1)"`, `"(1)(a)"`,
  `"(1)(a)(ii)"`. -/
structure Sec where
  ctx : String
  label : String
  repealed : Bool
  subs : List String

/-- One cross-reference found in the text.

* `site` names the provision the reference sits in.
* `ctx`, `label` name the target section; `sub` is the cited
  subdivision path, or `""` when the reference names a whole section.
* `secPos` is the claimed position of the target in the section list,
  and `subPos` the claimed position of `sub` in that section's `subs`.
  Both are hints for the checker and are ignored for dangling
  references. -/
structure Ref where
  site : String
  ctx : String
  label : String
  sub : String
  secPos : Nat
  subPos : Nat

/-- One defined term: the term as printed, the provision that defines
    it, and the scope its lead-in states (`"instrument"`, or the part,
    division or section it is limited to). -/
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

theorem str_beq_self (a : String) : (a == a) = true := decide_eq_true rfl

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

/-- Is this string in the list? -/
def hasStr (l : List String) (x : String) : Bool :=
  l.any fun y => y == x

theorem hasStr_of_mem {l : List String} {x : String} (h : x ∈ l) :
    hasStr l x = true :=
  any_of_mem h (str_beq_self x)

/-- Does this section have this context and label? -/
def Sec.named (s : Sec) (ctx label : String) : Bool :=
  s.ctx == ctx && s.label == label

theorem Sec.named_iff {s : Sec} {ctx label : String} :
    s.named ctx label = true ↔ s.ctx = ctx ∧ s.label = label := by
  unfold Sec.named
  constructor
  · intro h
    have h' := and_true h
    exact ⟨eq_of_beq h'.1, eq_of_beq h'.2⟩
  · intro h
    exact true_and_true (h.1 ▸ str_beq_self _) (h.2 ▸ str_beq_self _)

/-! ## Resolved references -/

/-- The reference resolves at the positions it carries. -/
def Ref.resolvesIn (secs : List Sec) (r : Ref) : Bool :=
  match nth? secs r.secPos with
  | none => false
  | some s =>
    s.named r.ctx r.label &&
      (r.sub == "" ||
        match nth? s.subs r.subPos with
        | none => false
        | some p => p == r.sub)

/-- Every reference in the list resolves at the positions it carries. -/
def allResolve (secs : List Sec) (refs : List Ref) : Bool :=
  refs.all fun r => r.resolvesIn secs

/-- What a successful check means: the cited section is in the list,
    and the cited subdivision, if any, is printed under it. The
    positions do not appear in the conclusion. -/
theorem resolvesIn_sound {secs : List Sec} {r : Ref}
    (h : r.resolvesIn secs = true) :
    ∃ s, s ∈ secs ∧ s.ctx = r.ctx ∧ s.label = r.label ∧
      (r.sub = "" ∨ r.sub ∈ s.subs) := by
  unfold Ref.resolvesIn at h
  cases hs : nth? secs r.secPos with
  | none => rw [hs] at h; exact nomatch h
  | some s =>
    rw [hs] at h
    have h' := and_true h
    have hn := Sec.named_iff.mp h'.1
    refine ⟨s, nth?_mem hs, hn.1, hn.2, ?_⟩
    cases or_true h'.2 with
    | inl he => exact Or.inl (eq_of_beq he)
    | inr hp =>
      cases hq : nth? s.subs r.subPos with
      | none => rw [hq] at hp; exact nomatch hp
      | some p =>
        rw [hq] at hp
        exact Or.inr (eq_of_beq hp ▸ nth?_mem hq)

theorem allResolve_sound {secs : List Sec} {refs : List Ref}
    (h : allResolve secs refs = true) :
    ∀ r, r ∈ refs → ∃ s, s ∈ secs ∧ s.ctx = r.ctx ∧ s.label = r.label ∧
      (r.sub = "" ∨ r.sub ∈ s.subs) :=
  fun r hr => resolvesIn_sound (all_mem h r hr)

theorem allResolve_append {secs : List Sec} {a b : List Ref}
    (ha : allResolve secs a = true) (hb : allResolve secs b = true) :
    allResolve secs (a ++ b) = true :=
  all_append_true ha hb

/-- A resolved reference whose target section is a repeal placeholder.
    Such a reference resolves, but to text that is no longer live. -/
def Ref.hitsRepealed (secs : List Sec) (r : Ref) : Bool :=
  match nth? secs r.secPos with
  | none => false
  | some s => s.named r.ctx r.label && s.repealed

/-- The resolved references that land on a repeal placeholder, as
    (site, label, sub) triples. -/
def repealedHits (secs : List Sec) (refs : List Ref) :
    List (String × String × String) :=
  refs.filterMap fun r =>
    if r.hitsRepealed secs then some (r.site, r.label, r.sub) else none

/-! ## Dangling references -/

/-- No section in the list has the cited context and label. A full
    scan: the positions carried by the reference are not consulted. -/
def Ref.noSection (secs : List Sec) (r : Ref) : Bool :=
  secs.all fun s => !(s.named r.ctx r.label)

def allNoSection (secs : List Sec) (refs : List Ref) : Bool :=
  refs.all fun r => r.noSection secs

theorem noSection_sound {secs : List Sec} {r : Ref}
    (h : r.noSection secs = true) :
    ¬ ∃ s, s ∈ secs ∧ s.ctx = r.ctx ∧ s.label = r.label := by
  intro ⟨s, hs, hc, hl⟩
  have h1 := all_mem h s hs
  have h2 : s.named r.ctx r.label = true := Sec.named_iff.mpr ⟨hc, hl⟩
  rw [h2] at h1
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
  (secs.any fun s => s.named r.ctx r.label) &&
    secs.all fun s => !(s.named r.ctx r.label) || !(hasStr s.subs r.sub)

def allNoSub (secs : List Sec) (refs : List Ref) : Bool :=
  refs.all fun r => r.noSub secs

theorem noSub_sound {secs : List Sec} {r : Ref}
    (h : r.noSub secs = true) :
    (∃ s, s ∈ secs ∧ s.ctx = r.ctx ∧ s.label = r.label) ∧
    ¬ ∃ s, s ∈ secs ∧ s.ctx = r.ctx ∧ s.label = r.label ∧ r.sub ∈ s.subs := by
  unfold Ref.noSub at h
  have h' := and_true h
  constructor
  · have ⟨s, hs, hn⟩ := any_mem h'.1
    exact ⟨s, hs, Sec.named_iff.mp hn⟩
  · intro ⟨s, hs, hc, hl, hsub⟩
    have h1 := all_mem h'.2 s hs
    have h2 : s.named r.ctx r.label = true := Sec.named_iff.mpr ⟨hc, hl⟩
    have h3 : hasStr s.subs r.sub = true := hasStr_of_mem hsub
    rw [h2, h3] at h1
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

/-! ## Section identities and defined terms -/

/-- The (context, label) pairs that occur more than once, each listed
    once per extra occurrence, in document order. An empty list means
    every section identity is unique. -/
def dupSections : List Sec → List (String × String)
  | [] => []
  | s :: rest =>
    if rest.any fun t => t.named s.ctx s.label then
      (s.ctx, s.label) :: dupSections rest
    else dupSections rest

/-- The (scope, term) pairs defined more than once in the same scope. -/
def dupDefs : List Def → List (String × String)
  | [] => []
  | d :: rest =>
    if rest.any fun e => e.scope == d.scope && e.term == d.term then
      (d.scope, d.term) :: dupDefs rest
    else dupDefs rest

/-- Every definition's site names a section of the instrument. The
    positions are hints, as for references. -/
def defsSited (secs : List Sec) (sites : List (String × String × Nat)) : Bool :=
  sites.all fun x =>
    match nth? secs x.2.2 with
    | none => false
    | some s => s.named x.1 x.2.1

/-! ## Plain string lists (parts, schedules) -/

/-- A named item is at its claimed position in a list of names. -/
def namedAt (names : List String) (target : String) (pos : Nat) : Bool :=
  match nth? names pos with
  | none => false
  | some n => n == target

theorem namedAt_sound {names : List String} {target : String} {pos : Nat}
    (h : namedAt names target pos = true) : target ∈ names := by
  unfold namedAt at h
  cases hn : nth? names pos with
  | none => rw [hn] at h; exact nomatch h
  | some n => rw [hn] at h; exact eq_of_beq h ▸ nth?_mem hn

end VancouverLaw
