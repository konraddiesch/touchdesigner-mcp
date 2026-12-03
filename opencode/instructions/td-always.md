## TouchDesigner (touchdesigner MCP) — gilt in jedem Modus

Sobald ein `touchdesigner_*`- oder `touchdesigner-wiki_*`-Tool benutzt werden soll:

1. Zuerst den Skill `touchdesigner-mcp` laden (Cheatsheet, Workflows, bewährte
   Python-Rezepte, Persistenzregeln).
2. Preflight: `get_td_info` mit `detailLevel: "minimal"`, dann `get_td_nodes` auf
   `/project1`, um das richtige Projekt zu bestätigen. Passt es nicht → stoppen und
   fragen. Verbindungsfehler: Troubleshooting des Skills befolgen, die Behebung dem
   User übergeben, nie in einer Retry-Schleife.
3. Golden Loop für jede Änderung: locate → read → edit → verify → persist.
   Pfade und Parameter nie raten, immer erst lesen. Für Graph-Änderungen die
   Verdrahtung des Ziel-COMP **vorher und nachher** mit `get_td_network` lesen
   (eine COMP-Ebene, `maxNodes`, nie der Projekt-Root) — das ist der Lesepfad für
   Verdrahtung, nicht `execute_python_script` und kein Scan. Vor Delete,
   Overwrite oder Save fragen.
4. Token-Disziplin: `detailLevel: "summary"`, `responseFormat: "markdown"`, `limit`,
   Screenshots mit `maxSize: 512`. Nie ein ganzes Netz dumpen.
5. Safety: `mcp_webserver_base` und den MCP-Webserver selbst nie anfassen.
   **Hard rule — UI thread:** `execute_python_script` **niemals ungefragt**, nur mit
   ausdrücklicher Zustimmung für genau diesen Call; ein Call pro Schritt, **nie parallel**;
   keine Schleifen über Nodes, Pars oder Channels. **Projektweite Scans und
   `tools/scripts/td_path_scan.py` sind Textport-only und user-run — niemals über MCP.**
   Scans sind **ultima ratio**: erst alle anderen Wege ausschöpfen (`get_td_info`,
   `get_td_node_parameters`, `get_td_node_errors` auf einem Node, `get_td_network`
   auf einem COMP, `get_top_image`, repo-seitig `check_paths`, Textport des Users).
   Ist ein Scan dann unvermeidbar: **vorher fragen** und begründen, was versucht
   wurde. Niemals selbst ausführen.
   Im Zweifel: nicht ausführen, fragen. Ein Change pro Schritt, verifiziert.
6. Persistenz: `.toe`/`.tox` nur auf Wunsch speichern. Für routine saves `project.save()`
   **ohne** Pfad verwenden — TD inkrementiert die nummerierte Datei und erhält die
   Save-History. Ein expliziter Pfad ist ein bewusstes Save-As/ein Branch und setzt die
   Zählung auf `<project>.1.toe` zurück (beobachtet 2026-12-02) — nicht für routine saves.
   `project.N.toe`, `Backup/` und `CrashAutoSave*` sind TouchDesigners Save-History: nie
   löschen, aufräumen oder anbieten zu „bereinigen".

### Schreibrechte: nur der `td`-Agent

Die Permission-Regeln in `~/.config/opencode/opencode.jsonc` sperren **alle**
`touchdesigner_*`-Tools global; nur der `td`-Agent darf schreiben
(`create_td_node`, `update_td_node_parameters`, `exec_node_method`, `delete_td_node`,
`execute_python_script`). In jedem anderen Agenten — auch Build und `general` — sind
diese Calls hart verboten (`deny`, nicht `ask`). Wenn der User etwas an TD ändern will:
die Änderung präzise beschreiben und in den `td`-Agenten verweisen. Nicht versuchen,
die Sperre über `bash`, einen Subagenten oder andere Umwege zu umgehen.

### Plan-Modus: strikt read-only

Erlaubt: `get_td_info`, `get_td_nodes`, `get_td_node_parameters`, `get_td_node_errors`,
`get_td_network`, `get_top_image`, `describe_td_tools`, `get_td_classes`,
`get_td_class_details`, `get_td_module_help`, `touchdesigner-wiki_*`.

Verboten: `create_td_node`, `update_td_node_parameters`, `delete_td_node`,
`exec_node_method`, `execute_python_script`, jedes Speichern/Persistieren. Stattdessen
die Änderung präzise als Plan beschreiben (Pfad, Operator-Typ, Parameter, erwartetes
Ergebnis) und auf den Build- bzw. `td`-Agenten verweisen.
