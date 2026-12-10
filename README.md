# Concesionarios (Odoo 19)

El concesionario es **la empresa** (`res.partner`) marcada como tal. Es el único registro del concesionario para
todos los módulos que lo usan (cotizador, posventa): no hay un modelo aparte que mantener igual a mano.

## Qué agrega

En la ficha de la empresa (pestaña *Ventas y compras*, solo para el Administrador de Concesionarios):

| Campo | Para qué |
|---|---|
| **Es Concesionario** | Marca la empresa. Al marcarla se crea su equipo de ventas, con su nombre. |
| **Código de Cliente SAP** | Número de cliente en SAP, hasta 10 dígitos, sin repetir. Sirve para cualquier contacto. |
| **Supervisor de Zona** | Usuario de la empresa que supervisa al concesionario. |
| **Equipo de Ventas** | El equipo del concesionario: su líder es el usuario administrador del concesionario y sus miembros, los vendedores. |

**Ajustes › Usuarios y compañías › Concesionarios** lista los concesionarios.

## Quién pertenece a un concesionario

`res.users._concesionarios()` es la única definición. Pertenece quien:

- tiene un contacto que es la empresa o cuelga de ella, **o**
- es líder o miembro de su equipo de ventas.

Un usuario interno cuyo contacto cuelga de la empresa se suma solo al equipo. Un vendedor de dos concesionarios
cuelga de una empresa y se agrega a mano al equipo de la otra (hay que activar *Membresías múltiples* en los
ajustes de Ventas). Un usuario portal pertenece solo por contacto.

Las reglas de acceso de cada módulo tienen que usar esta misma definición.

Odoo guarda en caché el dominio ya evaluado de las reglas de acceso. Por eso el módulo vacía la caché cuando
cambia la empresa de un contacto, o el líder, los miembros o el concesionario de un equipo: quien cambia de
concesionario deja de ver lo del anterior en el acto.

## Pantallas sin lo que no se usa

Odoo trae campos, botones y menús que por ahora no se usan. El módulo los deja solo para el *Administrador de
Concesionarios*; no se borra nada.

- **Ficha del contacto**: sin *Reuniones*, *Puesto de trabajo*, *Sitio web*, *Idioma*, *Propiedades*, *ID de la
  empresa*, *Referencia*, *Industria*, *GLN* ni *Método de entrega*.
- **Menús**: sin *Calendario*, *Tableros*, *Sitio web*, *Aplicaciones* ni los *Canales* y la *Configuración* de
  Conversaciones.

Cada módulo suma lo suyo: las vistas, extendiendo `_concesionarios_solo_admin()` del modelo con las expresiones
XPath de lo que reserva; los menús, extendiendo `ir.ui.menu._concesionarios_menus_solo_admin()`. Lo que no existe
(un campo o un menú de un módulo que no está instalado) se ignora. Para volver a mostrar algo, se saca de la lista.

## Equipos internos

Un equipo de ventas sin concesionario es un equipo interno: este módulo no lo toca.

## Tests

```
odoo -d <base> -i concesionarios --test-enable --test-tags /concesionarios --stop-after-init
```
