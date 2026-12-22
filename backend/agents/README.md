# Virtual agent coordination

The agent API is a grid-based software simulation. It does not connect to
robots, aircraft, emergency services, radio networks, or field teams.

Task assignment selects the nearest available agent of a requested type.
Routes use four-direction A* through caller-provided non-blocked cells.
Movement advances only when `/api/agents/advance` is called. A changed hazard
map triggers a path replan; inaccessible tasks are marked blocked. Resource
units are abstract prototype values, not equipment or staffing estimates.

The latest IGNIS fire grid can be projected onto the 20 by 20 planning map as
blocked cells. Projection uses grid-relative nearest-cell scaling and is a
visual planning aid only, not a safety map. A firefighter can submit
suppression only after simulated arrival at a cell that maps to an active fire
cell; simulation state is persisted using the regular IGNIS step checkpoint.
