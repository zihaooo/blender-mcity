"""How far thin things lie above the surface that carries them, in metres. One list, so that nothing flickers or hides another."""
PAINT = .010      # as in rule 12 of AGENTS.md. Whether 3 mm is better is a question to the user
STAIN = .0112     # dirt, oil, tape
JOINT = .0116     # joints and paving seams
CRACK = .0120     # open and sealed cracks: the sealer runs over old paint
