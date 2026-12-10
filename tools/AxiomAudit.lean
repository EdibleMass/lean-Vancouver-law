import Lean
import VancouverLaw

/-!
# Axiom audit

Run with `lake env lean tools/AxiomAudit.lean`.

Walks every declaration that the modules of this project add to the
environment (hand-written and generated alike) and collects the axioms
each one depends on, transitively. The audit passes only if that set is
empty for every declaration.

That one condition covers the three project rules at once:

* a `sorry` anywhere shows up as the axiom `sorryAx`;
* `native_decide` shows up as `Lean.ofReduceBool` / `Lean.trustCompiler`;
* an added `axiom` shows up as itself.

It is stricter than the usual allowance for Lean's three standard
axioms (`propext`, `Classical.choice`, `Quot.sound`): nothing here needs
them, so none is allowed.

One exemption, stated so that it is not a surprise: for every
`structure`, Lean itself generates a lemma `T.mk.injEq`, and Lean proves
that lemma with `propext`. Those lemmas are written by the compiler, not
by this project, and no theorem here uses them. They are allowed
`propext` and nothing else, and the audit prints how many it saw.
-/

open Lean Elab Command

/-- Is this module part of the project library? -/
def projectModule (m : Name) : Bool :=
  m.getRoot == `VancouverLaw

elab "#audit_axioms" : command => do
  let env ← getEnv
  let mods := env.header.moduleNames
  let mut names : Array Name := #[]
  for (n, _) in env.constants.map₁.toList do
    match env.getModuleIdxFor? n with
    | some idx =>
      if projectModule mods[idx.toNat]! then names := names.push n
    | none => pure ()
  let mut bad : Array (Name × Array Name) := #[]
  let mut theorems : Nat := 0
  let mut exempt : Nat := 0
  for n in names do
    let axs ← liftCoreM <| collectAxioms n
    let compilerInjEq := n.isStr && n.getString! == "injEq"
    if compilerInjEq then
      exempt := exempt + 1
      if !(axs.all (· == ``propext)) then bad := bad.push (n, axs)
    else if !axs.isEmpty then bad := bad.push (n, axs)
    if let some (.thmInfo _) := env.find? n then theorems := theorems + 1
  if names.isEmpty then
    throwError "axiom audit: found no project declarations; the audit itself is broken"
  if bad.isEmpty then
    logInfo m!"axiom audit: {names.size} declarations ({theorems} theorems) \
      in VancouverLaw.*; none depends on any axiom \
      ({exempt} compiler-generated injEq lemmas allowed propext only)"
  else
    let lines := bad.toList.map fun (n, axs) => s!"  {n}: {axs.toList}"
    throwError "axiom audit FAILED: {bad.size} declarations depend on axioms\n{"\n".intercalate lines}"

#audit_axioms
