// Power Query parameter. Create it first (Home > Manage Parameters > New) with this name and type Text.
// DataRoot: absolute folder of the generated dataset, no trailing backslash, e.g.
//   C:\path\to\Synthetic Decision Lab\projects\08-sdl-liquidity\data
// Build it with: python projects/08-sdl-liquidity/src/generation/build_dataset.py --env demo
"<REPO>\projects\08-sdl-liquidity\data" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]
