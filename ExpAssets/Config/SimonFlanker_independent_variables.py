from klibs.KLStructure import FactorSet, Block
from klibs import P


# Define the different factor sets for Simon and Flanker blocks

"""
Factors:

- target_loc: The location of the target arrow. Can be up, down, left, or right
              of fixation.

- target_type: The direction of the target arrow (left or right).

- flanker_type: The type of flanker surrounding the target arrow. Can be congruent
    (same direction), incongruent (opposite direction), neutral (an X), or none.

"""

exp_factors = FactorSet({
    'target_loc': ['up', 'down', 'left', 'right'],
    'target_type': ['left', 'right'],
    'flanker_type': ['congruent', 'incongruent', 'neutral', 'neutral'],
})

simon_factors = exp_factors.override({
    'flanker_type': ['none']
})

flanker_factors = exp_factors.override({
    'target_loc': ['up', 'down']
})


# Define the different block types and session structures

simon = Block(simon_factors, label='simon', trials=64)
flanker = Block(flanker_factors, label='flanker', trials=64)

if P.condition == "S1":
    structure = [simon, simon, flanker, flanker]
else:
    structure = [flanker, flanker, simon, simon]
