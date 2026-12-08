// Power Query parameter. Create it first (Home > Manage Parameters > New) with this name and type Text.
// DataRoot: absolute folder of the generated dataset, no trailing backslash, e.g.
//   C:\path\to\Synthetic Decision Lab\projects\04-sdl-performance\data
// Build it with: python projects/04-sdl-performance/src/generation/build_dataset.py --env demo
"<REPO>\projects\04-sdl-performance\data" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]
