"""Game modules live here.

Each game is its own module in this package that registers a
``GameDefinition`` via ``gameorbit.registry.register_game``. Discovery
imports every submodule of this package on startup (see
``gameorbit.discovery``). Snake is registered in Prompt 002.
"""
