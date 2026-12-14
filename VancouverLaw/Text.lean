import VancouverLaw.Basic

/-!
# VancouverLaw.Text

The words of an instrument, as plain values, and two checks that tie
them to its structure. Used for the City's by-laws, whose text is
encoded (see NOTICE.md for the terms). The Charter's text is not.

A *passage* is a run of words that belongs to one provision: a
section's own words before its first subdivision, a subdivision's
words, a definition, or words that follow a provision's subdivisions
("by the end of the fiscal year;" after the last item of a list). A
provision can have several passages; the first in document order is its
*head*.

What the kernel checks, for each by-law:

* every passage sits at an encoded section, and at a subdivision printed
  under it when it names one (`allPlaced`, sound by `allPlaced_sound`);
* the heads, in document order, are exactly the encoded sections and
  subdivision paths, in the order the structure lists them
  (`heads paras = keysOf secs`, read by `worded_sound`): no provision is
  without words, and no passage opens a provision the structure lacks.

Neither check looks at the words themselves. Whether the words are the
source's words is a matter for the parser and its script checks
(`results/script/`), not for the kernel.
-/

namespace VancouverLaw

/-- One passage.

* `ctx`, `label`, `path` name the provision it belongs to; `path` is
  `""` for the section's own words.
* `head` is true for the first passage of its provision in document order.
* `blk`, `off`, `subPos` are the claimed position of the provision in
  the section table, as for a `Ref`. They are hints and nothing more.
* `text` is the words, with line breaks undone. -/
structure Para where
  ctx : String
  label : String
  path : String
  head : Bool
  blk : Nat
  off : Nat
  subPos : Nat
  text : String

/-- The passage as a reference to its own provision, so that the check
    for references can be reused. -/
def Para.asRef (p : Para) : Ref := ⟨"", p.ctx, p.label, p.path, p.blk, p.off, p.subPos⟩

/-- Every passage sits at the provision it names, at the position it carries. -/
def allPlaced (table : List (List Sec)) (ps : List Para) : Bool :=
  ps.all fun p => p.asRef.resolvesIn table

theorem allPlaced_sound {table : List (List Sec)} {ps : List Para}
    (h : allPlaced table ps = true) :
    ∀ p, p ∈ ps → ∃ s, s ∈ flat table ∧ s.ctx = p.ctx ∧ s.label = p.label ∧
      (p.path = "" ∨ p.path ∈ s.subs) :=
  fun p hp => resolvesIn_sound (all_mem h p hp)

theorem allPlaced_append {table : List (List Sec)} {a b : List Para}
    (ha : allPlaced table a = true) (hb : allPlaced table b = true) :
    allPlaced table (a ++ b) = true :=
  all_append_true ha hb

/-! ## Every provision has words -/

/-- A provision: context, section label, subdivision path (`""` for the section itself). -/
abbrev Key := String × String × String

def keysUnder (ctx label : String) : List String → List Key
  | [] => []
  | q :: rest => (ctx, label, q) :: keysUnder ctx label rest

/-- The provisions of the structure, in order: each section, then the
    paths printed under it. -/
def keysOf : List Sec → List Key
  | [] => []
  | s :: rest => (s.ctx, s.label, "") :: (keysUnder s.ctx s.label s.subs ++ keysOf rest)

/-- The provisions the head passages open, in document order. -/
def heads : List Para → List Key
  | [] => []
  | p :: rest =>
    match p.head with
    | true => (p.ctx, p.label, p.path) :: heads rest
    | false => heads rest

theorem mem_keysUnder {ctx label q : String} :
    ∀ {l : List String}, q ∈ l → (ctx, label, q) ∈ keysUnder ctx label l
  | _ :: _, List.Mem.head _ => List.Mem.head _
  | _ :: rest, List.Mem.tail _ h => List.Mem.tail _ (mem_keysUnder (l := rest) h)

theorem section_mem_keysOf {s : Sec} :
    ∀ {secs : List Sec}, s ∈ secs → (s.ctx, s.label, "") ∈ keysOf secs
  | _ :: _, List.Mem.head _ => List.Mem.head _
  | t :: _, List.Mem.tail _ h =>
    List.Mem.tail _ (mem_app_right (keysUnder t.ctx t.label t.subs) (section_mem_keysOf h))

theorem sub_mem_keysOf {s : Sec} {q : String} (hq : q ∈ s.subs) :
    ∀ {secs : List Sec}, s ∈ secs → (s.ctx, s.label, q) ∈ keysOf secs
  | _ :: rest, List.Mem.head _ =>
    List.Mem.tail _ (mem_app_left (keysOf rest) (mem_keysUnder hq))
  | t :: _, List.Mem.tail _ h =>
    List.Mem.tail _ (mem_app_right (keysUnder t.ctx t.label t.subs) (sub_mem_keysOf hq h))

theorem mem_heads {k : Key} :
    ∀ {ps : List Para}, k ∈ heads ps → ∃ p, p ∈ ps ∧ p.head = true ∧ (p.ctx, p.label, p.path) = k
  | [], h => nomatch h
  | p :: rest, h => by
    cases hp : p.head with
    | true =>
      have h' : k ∈ (p.ctx, p.label, p.path) :: heads rest := by
        unfold heads at h; rw [hp] at h; exact h
      cases h' with
      | head => exact ⟨p, List.Mem.head _, hp, rfl⟩
      | tail _ hm =>
        have ⟨q, hq, hh, he⟩ := mem_heads hm
        exact ⟨q, List.Mem.tail _ hq, hh, he⟩
    | false =>
      have h' : k ∈ heads rest := by
        unfold heads at h; rw [hp] at h; exact h
      have ⟨q, hq, hh, he⟩ := mem_heads h'
      exact ⟨q, List.Mem.tail _ hq, hh, he⟩

/-- What the equation means: every section, and every path printed under
    it, is opened by a passage. -/
theorem worded_sound {ps : List Para} {secs : List Sec} (h : heads ps = keysOf secs) :
    ∀ s, s ∈ secs →
      (∃ p, p ∈ ps ∧ p.head = true ∧ p.ctx = s.ctx ∧ p.label = s.label ∧ p.path = "") ∧
      ∀ q, q ∈ s.subs →
        ∃ p, p ∈ ps ∧ p.head = true ∧ p.ctx = s.ctx ∧ p.label = s.label ∧ p.path = q := by
  intro s hs
  constructor
  · have hk : (s.ctx, s.label, "") ∈ heads ps := h ▸ section_mem_keysOf hs
    have ⟨p, hp, hh, he⟩ := mem_heads hk
    exact ⟨p, hp, hh, congrArg (·.1) he, congrArg (·.2.1) he, congrArg (·.2.2) he⟩
  · intro q hq
    have hk : (s.ctx, s.label, q) ∈ heads ps := h ▸ sub_mem_keysOf hq hs
    have ⟨p, hp, hh, he⟩ := mem_heads hk
    exact ⟨p, hp, hh, congrArg (·.1) he, congrArg (·.2.1) he, congrArg (·.2.2) he⟩

/-! ## Headings

Words that stand before a section and belong to no provision: in a
by-law printed with a cover, the centred "SECTION 6" / "UTILITIES AND
FIRE SAFETY SYSTEMS" over sections 6.1, 6.2, ...; a heading at the
margin over one section ("Utilities"); and a schedule's title and
opening words. Each is kept, in document order, with the label of the
section it stands before. The kernel checks that every heading stands
before an encoded section (`headingsPlaced`). That the sections under
"SECTION n" are numbered n, n.1, n.2, ... is a check of the parser's,
not of the kernel's. -/

/-- One heading. `kind` is `"part"` ("SECTION n" and its title),
    `"subheading"`, `"schedule"` (a schedule's own heading and title) or
    `"lead_in"` (a schedule's words before its first section). -/
structure Heading where
  ctx : String
  before : String
  kind : String
  lines : List String

/-- The heading stands before a section the structure has. -/
def Heading.placed (secs : List Sec) (h : Heading) : Bool :=
  secs.any fun s => s.named h.ctx h.before

def headingsPlaced (secs : List Sec) (hs : List Heading) : Bool :=
  hs.all (Heading.placed secs)

theorem headingsPlaced_sound {secs : List Sec} {hs : List Heading}
    (h : headingsPlaced secs hs = true) :
    ∀ x, x ∈ hs → ∃ s, s ∈ secs ∧ s.ctx = x.ctx ∧ s.label = x.before := by
  intro x hx
  have ⟨s, hs', hn⟩ := any_mem (all_mem h x hx)
  exact ⟨s, hs', Sec.named_iff.mp hn⟩

end VancouverLaw
