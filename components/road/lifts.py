"""How far thin things lie above the surface that carries them, in metres. One list, so that nothing flickers or hides another."""
BORDER = .0015    # strip on the border of two surfaces. Higher up it shows, from the side, a line of the paler surface behind it
UNDER = .0022     # joints that were painted over, or lie beside and below a stripe: letters and lines hide them
PAINT = .003      # as thick as thermoplastic markings (rule 12 of AGENTS.md); lower it would flicker in the 3D view
STAIN = .0042     # dirt, oil, tape
JOINT = .0046     # joints and paving seams
CRACK = .0050     # open and sealed cracks: the sealer runs over old paint
SINK = .0021      # stains, joints and cracks lie this much lower where no paint lies below them. In a flat view from 8 m, 1 mm too high moves a
                  # crack by half a centimetre in the picture
