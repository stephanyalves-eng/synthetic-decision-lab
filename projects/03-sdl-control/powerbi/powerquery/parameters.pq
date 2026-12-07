// Power Query parameter. Create it first (Home > Manage Parameters > New) with this name and type Text.
// DataRoot: absolute folder of the generated dataset, no trailing backslash, e.g.
//   C:\path\to\Synthetic Decision Lab\projects\03-sdl-control\data
// Build it with: python projects/03-sdl-control/src/generation/build_dataset.py --env demo
// and the scenario tables with: python projects/03-sdl-control/src/simulation/scenarios.py --env demo
"<REPO>\projects\03-sdl-control\data" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]
