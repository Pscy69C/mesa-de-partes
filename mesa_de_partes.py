"""Mesa de Partes Digital. Ejecutar con Python 3.9 o superior."""
import hashlib
import hmac
import json
import re
import secrets
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from datetime import datetime
from math import ceil
from time import monotonic
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parent
MAX_INTENTOS_LOGIN = 3
SEGUNDOS_BLOQUEO = 60


def escribir(path, contenido):
    temporal = path.with_suffix('.tmp')
    temporal.write_text(contenido, encoding='utf-8')
    temporal.chmod(0o600)
    temporal.replace(path)


class Aplicacion(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Mesa de Partes')
        self.geometry('1000x680')
        self.minsize(800, 600)
        self.usuarios = json.loads((BASE / 'usuarios.json').read_text(encoding='utf-8')) if (BASE / 'usuarios.json').exists() else {}
        self.datos = []
        if (BASE / 'expedientes.txt').exists():
            for linea in (BASE / 'expedientes.txt').read_text(encoding='utf-8').splitlines():
                campos = linea.split('|')
                if len(campos) == 3:
                    codigo, nombre, tramite = campos
                    campos = [codigo, nombre, '', '', '', tramite, '', '']
                if len(campos) not in (6, 8):
                    raise ValueError('Hay una línea inválida en expedientes.txt.')
                self.datos.append(campos + [''] * (8 - len(campos)))
        self.sesion = None
        ttk.Style().configure('TButton', padding=7)
        self.login()

    def limpiar(self):
        for widget in self.winfo_children():
            widget.destroy()

    def campo(self, padre, titulo, secreto=False):
        ttk.Label(padre, text=titulo).pack(anchor='w', pady=(10, 3))
        entrada = ttk.Entry(padre, show='•' if secreto else '', width=45)
        entrada.pack(fill='x')
        return entrada

    def campo_correo(self, padre):
        ttk.Label(padre, text='Correo').pack(anchor='w', pady=(10, 3))
        fila = ttk.Frame(padre)
        fila.pack(fill='x')
        entrada = ttk.Entry(fila, width=40)
        entrada.pack(side='left', fill='x', expand=True)

        def insertar_arroba(evento=None):
            if entrada.selection_present():
                entrada.delete('sel.first', 'sel.last')
            entrada.insert('insert', '@')
            entrada.focus_set()
            return 'break'

        ttk.Button(fila, text='@', width=3, command=insertar_arroba).pack(side='right', padx=(6, 0))
        return entrada

    def login(self):
        self.sesion = None
        self.limpiar()
        panel = ttk.Frame(self, padding=30)
        panel.place(relx=.5, rely=.5, anchor='center')
        ttk.Label(panel, text='Mesa de Partes', font=('', 22, 'bold')).pack(pady=(0, 15))
        if not self.usuarios:
            self.formulario_usuario(panel, primero=True)
            return
        correo = self.campo_correo(panel)
        clave = self.campo(panel, 'Contraseña', True)
        intentos = MAX_INTENTOS_LOGIN
        bloqueado_hasta = 0
        mostrar = tk.BooleanVar(master=panel)
        ttk.Checkbutton(panel, text='Mostrar contraseña', variable=mostrar,
                        command=lambda: clave.configure(show='' if mostrar.get() else '•')).pack(anchor='w')
        aviso = ttk.Label(panel)

        def actualizar_bloqueo():
            nonlocal intentos
            segundos = ceil(bloqueado_hasta - monotonic())
            if segundos > 0:
                aviso.configure(text=f'Acceso bloqueado. Intenta en {segundos} s.')
                panel.after(250, actualizar_bloqueo)
            else:
                intentos = MAX_INTENTOS_LOGIN
                aviso.configure(text=f'Ya puedes ingresar. Intentos disponibles: {intentos}.')
                boton.state(['!disabled'])

        def entrar():
            nonlocal intentos, bloqueado_hasta
            if monotonic() < bloqueado_hasta:
                return
            cuenta = self.usuarios.get(correo.get().strip().lower())
            if cuenta:
                resumen = hashlib.pbkdf2_hmac('sha256', clave.get().encode(), bytes.fromhex(cuenta['sal']), 600000).hex()
                if hmac.compare_digest(resumen, cuenta['hash']):
                    self.sesion = cuenta
                    self.principal()
                    return
            intentos -= 1
            if intentos == 0:
                bloqueado_hasta = monotonic() + SEGUNDOS_BLOQUEO
                boton.state(['disabled'])
                actualizar_bloqueo()
            else:
                aviso.configure(text=f'Correo o contraseña incorrectos. Intentos restantes: {intentos}.')

        boton = ttk.Button(panel, text='Ingresar', command=entrar)
        boton.pack(fill='x', pady=(16, 6))
        aviso.pack(anchor='w')
        clave.bind('<Return>', lambda evento: boton.invoke())
        correo.focus_set()

    def formulario_usuario(self, panel, primero=False):
        ttk.Label(panel, text='Crear administrador' if primero else 'Registrar trabajador', font=('', 15, 'bold')).pack(anchor='w')
        nombre = self.campo(panel, 'Nombre y apellidos')
        correo = self.campo_correo(panel)
        clave = self.campo(panel, 'Contraseña (mínimo 8 caracteres)', True)
        repetir = self.campo(panel, 'Repetir contraseña', True)
        def guardar():
            n, c, p = nombre.get().strip(), correo.get().strip().lower(), clave.get()
            if not n or not re.fullmatch(r'[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+', c):
                messagebox.showerror('Datos', 'Ingrese un nombre y un correo válido.')
                return
            if c in self.usuarios:
                messagebox.showerror('Datos', 'El correo ya está registrado.')
                return
            if len(p) < 8 or p != repetir.get():
                messagebox.showerror('Datos', 'Las contraseñas deben coincidir y tener al menos 8 caracteres.')
                return
            sal = secrets.token_hex(16)
            nuevos = dict(self.usuarios)
            nuevos[c] = dict(nombre=n, sal=sal, hash=hashlib.pbkdf2_hmac('sha256', p.encode(), bytes.fromhex(sal), 600000).hex(), administrador=primero)
            try:
                escribir(BASE / 'usuarios.json', json.dumps(nuevos, ensure_ascii=False, indent=2))
            except OSError as error:
                messagebox.showerror('No se pudo guardar', str(error))
                return
            self.usuarios = nuevos
            if primero:
                self.login()
            else:
                panel.winfo_toplevel().destroy()
        ttk.Button(panel, text='Crear cuenta', command=guardar).pack(fill='x', pady=20)

    def trabajador(self):
        if not self.sesion or not self.sesion.get('administrador'):
            return
        ventana = tk.Toplevel(self)
        ventana.title('Trabajador')
        ventana.transient(self)
        ventana.grab_set()
        panel = ttk.Frame(ventana, padding=25)
        panel.pack()
        self.formulario_usuario(panel)

    def principal(self):
        self.limpiar()
        panel = ttk.Frame(self, padding=24)
        panel.pack(fill='both', expand=True)
        cabecera = ttk.Frame(panel)
        cabecera.pack(fill='x')
        ttk.Label(cabecera, text='Expedientes', font=('', 22, 'bold')).pack(side='left')
        ttk.Button(cabecera, text='Cerrar sesión', command=self.login).pack(side='right')
        if self.sesion.get('administrador'):
            ttk.Button(cabecera, text='Registrar trabajador', command=self.trabajador).pack(side='right', padx=8)
        ttk.Label(panel, text=self.sesion['nombre']).pack(anchor='w', pady=(4, 16))
        barra = ttk.Frame(panel)
        barra.pack(fill='x', pady=(0, 12))
        ttk.Label(barra, text='Buscar').pack(side='left', padx=(0, 8))
        self.busqueda = ttk.Entry(barra)
        self.busqueda.pack(side='left', fill='x', expand=True)
        self.busqueda.bind('<KeyRelease>', lambda e: self.actualizar())
        ttk.Button(barra, text='Nuevo expediente', command=self.nuevo).pack(side='right', padx=(12, 0))
        ttk.Button(barra, text='Ordenar por código', command=self.ordenar).pack(side='right', padx=(12, 0))
        self.orden_codigo = False
        tabla = ttk.Frame(panel)
        tabla.pack(fill='both', expand=True)
        self.tabla = ttk.Treeview(tabla, columns=('codigo', 'nombre', 'dni', 'fecha'), show='headings', selectmode='browse')
        for columna, titulo, ancho in [('codigo', 'Código', 110), ('nombre', 'Solicitante', 300), ('dni', 'DNI', 100), ('fecha', 'Registro', 160)]:
            self.tabla.heading(columna, text=titulo)
            self.tabla.column(columna, width=ancho)
        scroll = ttk.Scrollbar(tabla, orient='vertical', command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        self.tabla.pack(fill='both', expand=True)
        self.tabla.bind('<<TreeviewSelect>>', self.seleccionar)
        self.estado = ttk.Label(panel)
        self.estado.pack(anchor='w', pady=6)
        formulario = ttk.Frame(panel)
        formulario.pack(fill='x')
        izquierda = ttk.Frame(formulario)
        izquierda.pack(side='left', fill='x', expand=True, padx=(0, 20))
        derecha = ttk.Frame(formulario)
        derecha.pack(side='left', fill='x', expand=True)
        self.nombre = self.campo(izquierda, 'Solicitante')
        self.dni = self.campo(izquierda, 'DNI')
        self.tramite = self.campo(derecha, 'Trámite')
        self.detalle = ttk.Label(derecha, text='')
        self.detalle.pack(anchor='w', pady=10)
        ttk.Button(derecha, text='Guardar', command=self.guardar).pack(anchor='e')
        self.indice = None
        self.actualizar()

    def actualizar(self):
        self.tabla.delete(*self.tabla.get_children())
        texto = self.busqueda.get().strip().casefold()
        registros = list(enumerate(self.datos))
        if self.orden_codigo:
            registros.sort(key=lambda item: (0, int(item[1][0][4:]))
                           if re.fullmatch(r'EXP-[0-9]+', item[1][0])
                           else (1, item[1][0].casefold()))
        for i, fila in registros:
            if not texto or any(texto in valor.casefold() for valor in fila[:3]):
                self.tabla.insert('', 'end', iid=str(i), values=(fila[0], fila[1], fila[2], f'{fila[3]} {fila[4]}'))
        self.estado.config(text=f'{len(self.tabla.get_children())} expedientes')

    def ordenar(self):
        self.orden_codigo = True
        self.actualizar()

    def nuevo(self):
        self.indice = None
        self.tabla.selection_remove(*self.tabla.selection())
        for campo in (self.nombre, self.dni, self.tramite):
            campo.delete(0, 'end')
        self.detalle.config(text='Nuevo expediente')
        self.nombre.focus_set()

    def seleccionar(self, evento=None):
        seleccion = self.tabla.selection()
        if not seleccion:
            return
        self.indice = int(seleccion[0])
        fila = self.datos[self.indice]
        for entrada, valor in zip((self.nombre, self.dni, self.tramite), (fila[1], fila[2], fila[5])):
            entrada.delete(0, 'end')
            entrada.insert(0, valor)
        self.detalle.config(text=f'{fila[0]} · Registro: {fila[3]} {fila[4]}\nModificación: {fila[6]} {fila[7]}' if fila[6] else f'{fila[0]} · Registro: {fila[3]} {fila[4]}\nSin modificaciones')

    def guardar(self):
        nombre, dni, tramite = (campo.get().strip() for campo in (self.nombre, self.dni, self.tramite))
        if not nombre or not tramite or not re.fullmatch(r'[0-9]{8}', dni):
            messagebox.showerror('Datos', 'Complete el solicitante, el trámite y un DNI de 8 dígitos.')
            return
        if any(c in nombre + tramite for c in '|\r\n'):
            messagebox.showerror('Datos', 'No se permiten barras verticales ni saltos de línea.')
            return
        nuevos = [fila[:] for fila in self.datos]
        ahora = datetime.now(ZoneInfo('America/Lima'))
        fecha, hora = ahora.strftime('%d/%m/%Y'), ahora.strftime('%H:%M:%S')
        if self.indice is None:
            numero = max([1000] + [int(f[0][4:]) for f in nuevos if re.fullmatch(r'EXP-[0-9]+', f[0])]) + 1
            nuevos.append([f'EXP-{numero}', nombre, dni, fecha, hora, tramite, '', ''])
        else:
            fila = nuevos[self.indice]
            if (nombre, dni, tramite) == (fila[1], fila[2], fila[5]):
                self.estado.config(text='Sin cambios')
                return
            if not messagebox.askyesno('Guardar', '¿Guardar los cambios del expediente?'):
                return
            fila[1], fila[2], fila[5], fila[6], fila[7] = nombre, dni, tramite, fecha, hora
        try:
            escribir(BASE / 'expedientes.txt', ''.join('|'.join(fila) + '\n' for fila in nuevos))
        except OSError as error:
            messagebox.showerror('No se pudo guardar', str(error))
            return
        self.datos = nuevos
        self.nuevo()
        self.actualizar()
        self.estado.config(text='Expediente guardado')


if __name__ == '__main__':
    try:
        Aplicacion().mainloop()
    except (OSError, ValueError, KeyError) as error:
        messagebox.showerror('No se pudo abrir', str(error))
