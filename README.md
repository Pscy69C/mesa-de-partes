# Mesa de Partes

Interfaz de escritorio para registrar, buscar y modificar expedientes.

## Abrir

Requiere Python 3.9 o superior con Tkinter.

```sh
python3 mesa_de_partes.py
```

En el primer inicio, crea la cuenta del administrador. El administrador puede registrar trabajadores. Cada trabajador puede registrar y modificar expedientes. Busca por código, solicitante o DNI; selecciona una fila para editarla.

Los datos se guardan junto al programa, en `expedientes.txt` y `usuarios.json`. Para continuar con datos anteriores, copia esos archivos a esta carpeta. No se incluyen en GitHub.

Las fechas usan la hora de Perú. Al editar se conserva la fecha de registro. Las contraseñas se almacenan mediante PBKDF2 con sal aleatoria.
