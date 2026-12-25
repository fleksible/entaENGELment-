# Toy-Phasen-Replay für #418

**FOKUS:** Einen vorhergesagten Toy-Schritt an zwei Producer-Beobachtungen prüfen.

ANNEX · DERIVED · SIMULATION_PROXY. Der opt-in Lauf übernimmt die Modellwahl
aus [Entwurf #423](https://github.com/fleksible/entaENGELment-/pull/423)
ausschließlich für diesen Test. Die HUD-Anbindung steht auf HOLD, Kη-03 auf UNBOUND.
Graining, Blindseite und Sphärenstatus bleiben jeweils UNRESOLVED.

## Ausführen

Im Repository-Root mit der Projektumgebung aus `make install-dev` und Node gemäß
`package.json` ausführen. Die Ausgabe des ersten Befehls enthält beide
Snapshots, die deklarierte Transformation und das lokale Receipt.

```sh
.venv/bin/python -m tools.toy_phase_replay > /tmp/toy-phase.json
.venv/bin/python -m tools.toy_phase_replay --check /tmp/toy-phase.json
.venv/bin/python -m pytest -q tests/unit/test_toy_phase_replay.py
```

Der zweite Befehl erzeugt die Referenz erneut und liefert bei einer Abweichung
Exitcode 1. Er erwartet die Beobachtungen und die Transformdefinition genau in
der Fassung dieses Exports. Der [bestehende Transportvalidator](../../ui-app/lib/tesser3takt-slice-phase.ts)
prüft das Receipt gegen diese Referenz mit seiner Kreistoleranz von 1e-10
Umläufen. Die Digests beziehen sich auf die Bytes der jeweils genannten Datei.
Ein geänderter Producer erfordert eine neue Prüfung der Schrittregel. Ein
geändertes Exportskript ist an seinem eigenen Digest erkennbar.

## Ein Schritt

Der [Producer](../../src/tools/toy_resonance_dataset.py) liefert bei n=256,
Seed 42 und Kopplung 0.35 die interne Phase a−b. Der Laufbezeichner bindet
Parameter, Schemakennung und den SHA-256 des Producers
`002d3857301225e8075fe2999f1a28d27ba67e5d781fb9ba174386ef8df5dc28`.
Beide Beobachtungen teilen einen Slice. Jeder Frame bezeichnet einen Sample
dieses Laufs. Die Zuordnung zu den benannten Zuständen von B-Q0-Q1 ist eine
synthetische Testkonvention.

| Sample | Normierte Koordinate | Boundary-Bezug | Beobachtung in Umläufen |
| --- | --- | --- | ---: |
| 0 | 0 | EXIT · hud:N04 | 0.9987812395239011 |
| 1 | 1/255 | ENTRY · hud:N05 | 0.9949478544744789 |

Der [Exporter](../../tools/toy_phase_replay.py) berechnet den Versatz aus
Quellphase und den für den nächsten Schritt vorgesehenen RNG-Werten.
Die deklarierte Regel liefert −0.003833385049422233 Umläufe.
Das separat gelesene Zielsample prüft die Vorhersage. Null bedeutet Gleichphase
modulo einem Umlauf, RIGHT ist eine Orientierungskonvention. Die Kreisposition
enthält keine Windungszahl. Der gemeinsame Modellursprung von Vorhersage und
Beobachtungen begrenzt die Aussage auf interne Reproduzierbarkeit.

## Gegenproben

Die [Tests](../../tests/unit/test_toy_phase_replay.py) prüfen drei Seeds samt
falschem Transform-Seed, geänderten Producer, gespeicherten Export, vertauschte
Samples, Boundary-Paar/-Hälfte/-Zustand, Slice, PLV als Einzelphase, Einheit,
Basis, Zielwert, Lauf- und Receipt-Herkunft sowie eine fälschlich als erhalten
deklarierte Windungszahl. Ein aus den Endwerten angepasster Transform mit fremder
Kennung und ein zusätzlicher voller Umlauf unter der ursprünglichen Kennung
müssen beide scheitern, obwohl die Endposition modulo 1 passt.
