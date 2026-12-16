# Diagramas Científicos HD, Control de Calidad y Retención

## 1. Diagramas Explicativos Fotorrealistas 2K (`Nano Banana 3`, `0` créditos)

Cuando la cámara externa no pueda mostrar anatomía interna, óptica retiniana, biomecánica o vectores de fuerza, integrar **1 o 2 diagramas 9:16 en 2K** dentro del desarrollo (`0:09–0:50`, nunca consecutivos y con zoom suave `1.00 -> 1.04`).

### Regla Obligatoria de 3 Filtros
1. **Base científica y veterinaria previa:** Antes de redactar el guion y los prompts, verificar literatura biológica, anatómica, veterinaria o entomológica fiable para confirmar medidas reales, conteo de extremidades, órganos internos y leyes físicas del fenómeno.
2. **Cortes anatómicos y esquemas limpios antes que escenas abiertas complejas:** Los modelos de imagen suelen romper direcciones espaciales cuando dibujan varios animales corriendo en plano abierto (p. ej. depredadores mirando o corriendo hacia la nada delante de la presa). Priorizar:
   - Secciones transversales o cortes anatómicos fotorrealistas en estilo documental BBC/NatGeo.
   - Esquemas unidireccionales o diagramas ópticos claros sobre el propio órgano o cabeza del animal.
   - **Tercio inferior despejado y oscuro** (gradiente natural de sombra/follaje/fondo) para que los subtítulos (`CAP_Y = 0.68 * H`) se lean sin chocar con el diagrama.
   - **Prohibido pedir texto incrustado:** `0` etiquetas o palabras dibujadas por IA dentro de la imagen; toda explicación numérica la aporta la voz y los subtítulos.
3. **Auditoría física y espacial obligatoria antes de animar/renderizar:** Inspeccionar cada imagen generada en pantalla completa verificando:
   - Dirección correcta de la mirada y sentido real del movimiento entre depredador y presa.
   - Anatomía exacta (número correcto de patas, ojos, antenas, alas o capas retinianas; cero fusiones raras).
   - Correspondencia exacta con la fuente científica consultada.
   - Si algo falla, **descartar y regenerar** (`flow_retry` o prompt ajustado) o construir el esquema técnico exacto por código sobre fotografía real.

### Convención para Video IA (`Flow MCP`)
- **Un único broker a la vez:** Si se trabaja con varios chats paralelos, solo el coordinador invoca herramientas de Flow MCP para evitar colisiones de sesión.
- **Imágenes clave primero (`0` créditos):** Animar el `.jpg` 2K a `.mp4` (p. ej. `5 s` silencioso `1080×1920 @ 30 fps` con `ffmpeg` o zoom en `render.py`) cuesta `0` créditos.
- **Video generativo (`Omni 1.2 Flash`, `12` créditos):** Reservar solo para procesos imposibles de filmar dentro del cuerpo (`0:15–0:52`), nunca en `0:00–0:03`, usando únicamente `first_frame` (sin `last_frame`), interpolando `24 -> 30 fps` (`minterpolate`) y auditando una tira de fotogramas a `8 fps`.

---

## 2. Control de Calidad Técnico y Visual Obligatorio

### Antes de cerrar `plan.json` (verificación preventiva con `scan_cutfree.py`)
1. **Mapear intervalos sin cortes internos:**
   ```bash
   python scripts/scan_cutfree.py spans src/ --output work/cutfree_spans.json
   ```
   Elegir únicamente timestamps `in` cuyo tramo `[in, in + dur]` caiga completo dentro de un intervalo libre de cortes (evita `flash frames` al ejecutar `qa.py`).
2. **Medir movimiento real en el recorte 9:16 y encuadre horizontal (`cx`):**
   ```bash
   python scripts/scan_cutfree.py check src/clip_4k.mp4 --in 72.8 --dur 3.5 --cx 0.50 --sheet previews/check_clip.jpg
   ```
   Exigir `has_cut == false` y `crop_mv >= 8.5` (movimiento en cámara real dentro del recorte 9:16). Si el sujeto se desplaza lateralmente, añadir 3 keyframes en `"box"` de `plan.json` para seguirlo sin fijarlo tanto que parezca estático sobre fondo plano.
3. **Eliminar logotipos de esquina y texto ajeno:**
   - Si una fuente 4K trae mosca fija en esquina superior izquierda (ej. `BBC`), añadir `"trim": [0.11, 0.0, 1.0, 1.0]` en ese plano y mantener los márgenes del `box` dentro de la zona recortada.
   - Si una toma contiene rótulos científicos o logos finales (ej. `KQED`, `CuriosityStream`, `ootheca`, flechas), descartar ese rango de segundos.
4. **Cero `mode: blur` y límites de fuentes:**
   - El `100 %` del video va en `mode: "crop"` (clips horizontales 4K) o `mode: "full"` (vertical nativo `1080×1920`).
   - Máximo **45 %** de los planos desde una misma fuente.
   - No reutilizar un tramo de la misma fuente separado por menos de `15 s` salvo que exista un corte duro verificado entre ambos tramos (`qa.py` lo valida).

### Después de `render.py` (`qa.py` + revisión manual cuadro a cuadro)
1. Ejecutar:
   ```bash
   python scripts/qa.py _produccion/<slug>/plan.json "<tema o animal>" --no-gemini
   ```
   Confirmar `PASS` (`fails: []`) en `qa.json`: duración `63.0–67.0 s`, planos `<= 4.0 s`, máximo `2` planos de baja variación nunca consecutivos, `-14 ± 1 LUFS`, pico `<= -1.0 dBTP`, `0 s` silencios muertos y cero saltos de corte dentro de planos. *(Quitar `--no-gemini` cuando haya cuota API disponible para añadir auditoría multimodal de audio y escena.)*
2. **Inspección visual directa sobre `video.mp4` y `clean.mp4`:**
   - **Tira del hook (`0.0–3.6 s` cada `0.4 s`):** confirmar realismo total, claridad en *mute* y sincronía con los primeros subtítulos.
   - **Hoja de los 18–22 planos (`3` fotogramas por plano: inicio, mitad, final):** verificar que en **ningún** fotograma aparezcan textos ajenos quemados, bordes cortando al sujeto, barras borrosas ni superposición del sticker `FOLLOW` sobre la cara del animal.
   - **Portada (`cover.jpg`):** inspeccionar siempre la imagen generada por `thumbnail.py` antes de empaquetar; si los trazos rojos/carbón tapan ojos o rostro del animal, probar otro segundo limpio de `clean.mp4` donde el tercio superior (`y = 280..680`) esté despejado.

---

## 3. Aprendizajes Empíricos de Retención e Interacción

- **Romper el `0 comentarios`:** Pedir explícitamente *"comment below"* genera rechazo o cero respuesta orgánica. En su lugar:
  1. Cerrar el tramo `0:38–0:55` con un **dilema o pregunta debatible natural** nacida del dato científico (p. ej. velocidad vs. sigilo, o comparación física cotidiana).
  2. Publicar un **Comentario Fijado conversacional** en inglés nada más programar o lanzar el video aportando un micro-dato extra o pregunta abierta para detonar el hilo.
- **Cola musical corta (`tail: 0.6`):** Dejar `2.0 s` de música sola al final provoca caídas de retención en la salida y estira innecesariamente la duración. Usar `tail: 0.6` sobre el último plano en movimiento, manteniendo el total entre **`63.0` y `65.0 s`** (supera el minuto real exigido por TikTok CRP tras compresión y agiliza el bucle en Shorts).
- **Horarios pico (audiencia EE. UU. / Hora del Este):** Publicar exclusivamente alrededor de **8:00 AM**, **1:00–2:00 PM** y **7:30 PM ET**. Publicar de madrugada con gancho débil hunde las impresiones iniciales por falta de masa crítica en la primera hora.
