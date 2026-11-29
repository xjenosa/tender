# The labelling rule

**One question, one answer per listing: could a supplier of rotating equipment
and spare parts bid on this?** Write `1` for yes and `0` for no in the `label`
column of `labels.csv`. Judge by WHAT is being bought, never by who is buying.

This is the same question the models are asked, so the labels are the answer
key. Change it by pull request before labelling, not after.

## The rule, in the order to apply it

1. **Rotating equipment, its parts and its drivers: 1.** Pumps, compressors,
   blowers, gas engines, generators and gensets, turbines, gearboxes, couplings,
   seals, impellers, bearings, and spares for any of them.
2. **Control and power gear that runs rotating equipment: 1.** Control panels,
   DCS, motor starters, variable drives, when the title ties them to a machine
   or to a package.
3. **A job that supplies parts as well as labour: 1.** "Supply and repair of
   pump spares" is a 1 because parts are bought.
4. **A pure service: 0.** Repair, maintenance, inspection, installation,
   rental, transport, security, catering, seismic, consulting, drilling units,
   software and manpower, when the title names no goods to be supplied.
5. **General materials: 0.** Pipe, cable, steel, gravel, chemicals, coatings,
   scaffolding, office goods and anything else that is not rotating equipment
   or a part of it.
6. **Instruments and valves: 0**, unless the title ties them to rotating
   equipment. A gas detector or a pressure controller on its own is a 0.
7. **A title that names no item: `?`.** "Stock material" says nothing, so it is
   not scored. Put the reason in `note`. Keep `?` rare: it is a way out of a
   hard call, not of every call.

## Why the services lean to 0

The app's model step leans to yes when unsure, because a missed tender costs a
bid (ADR 0003). The answer key does not lean. It says what is true, so the
study can measure how far each system leans away from it.

## Who labels, and how consistent

**Max labels every row.** The titles are in Indonesian, and Max is the only one
of us who reads it and knows the trade, so anyone else's label would be a guess
at a translation. One labeller cannot be checked against another, so the report
names this as a limitation.

**A week after labelling, Max labels 30 rows again**, picked at random, from a
copy with the first answers hidden. The share that match says how consistent
the answer key is, and the report gives it. A hard case becomes a rule above.

## How to label

- **Label from the title and the `jenis` column only.** Do not open the
  attachment, and do not look at what any model said.
- **Label from a blind copy**, with `label` and `note` cleared on every row, so
  earlier answers do not sway the new ones. A first pass on 44 rows was drafted
  by an AI assistant and removed before scoring; no model's label is ever kept.
- **Leave `label` empty if you have not decided.** An empty row is not scored.
