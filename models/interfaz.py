"""Pantallas y menús sin lo que no se usa: queda solo para los administradores.

Odoo trae campos, botones y menús que por ahora no se usan y confunden a quien carga datos. No se borran: se
les pone el grupo *Administrador de Concesionarios*, así el resto no los ve y un administrador sí.

- **Vistas**: cada modelo declara en `_concesionarios_solo_admin()` las expresiones XPath de lo que oculta, por
  tipo de vista. Se aplican a todo lo que coincida y se ignora lo que no existe (un campo de un módulo que no
  está instalado), cosa que una vista heredada no puede hacer.
- **Menús**: `ir.ui.menu._concesionarios_menus_solo_admin()` devuelve los identificadores de los menús que no se
  cargan para quien no es administrador; los de módulos que no están instalados se ignoran.

Ocultar algo solo ordena la pantalla: qué puede leer o escribir cada usuario lo deciden los permisos y las reglas.
"""
from lxml import etree

from odoo import api, models

## Grupo que sigue viendo todo.
GRUPO_ADMIN = 'concesionarios.group_concesionarios_admin'

## Menús generales que no ve quien no es administrador.
MENUS_SOLO_ADMIN = (
    'calendar.mail_menu_calendar',                             # Calendario
    'spreadsheet_dashboard.spreadsheet_dashboard_menu_root',   # Tableros
    'website.menu_website_configuration',                      # Sitio web
    'base.menu_management',                                    # Aplicaciones
    'mail.menu_channel',                                       # Conversaciones › Canales
    'mail.menu_configuration',                                 # Conversaciones › Configuración
)

## Ficha del contacto: lo que no se usa.
CONTACTO_SOLO_ADMIN = (
    "//button[@name='schedule_meeting']",                      # Reuniones
    "//field[@name='function']",                               # Puesto de trabajo
    "//field[@name='website']",                                # Sitio web
    "//field[@name='lang']",                                   # Idioma
    "//field[@name='properties']",                             # Propiedades
    "//label[@for='company_registry']",
    "//field[@name='company_registry']",                       # ID de la empresa
    "//field[@name='ref']",                                    # Referencia
    "//field[@name='industry_id']",                            # Industria
    "//field[@name='global_location_number']",                 # GLN
    "//field[@name='property_delivery_carrier_id']",           # Método de entrega
)


class Base(models.AbstractModel):
    """Todos los modelos: sus vistas pueden reservar elementos para los administradores."""
    _inherit = 'base'

    @api.model
    def _concesionarios_solo_admin(self):
        """Elementos de las vistas de este modelo que solo ven los administradores.

        Para ocultar algo en un modelo, extender este método y sumar sus expresiones.

        @return dict `{tipo de vista ('form', 'list'…): [expresiones XPath]}`.
        """
        return {}

    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        """Arma la vista y le pone el grupo de administradores a lo que el modelo reserva para ellos.

        Lo que ya tenía grupos los conserva: hace falta ser administrador y además lo que pedía Odoo.

        Se hace acá, antes de que Odoo filtre la vista por los grupos del usuario: el resultado es el mismo
        para todos y se guarda en caché una sola vez.

        @param view_id Id de la vista (o None para la vista por defecto).
        @param view_type Tipo de vista.
        @param options Opciones estándar de Odoo.
        @return Tupla (arch, vista) estándar.
        """
        arch, view = super()._get_view(view_id, view_type, **options)
        for expr in self._concesionarios_solo_admin().get(view_type, ()):
            for node in arch.xpath(expr):
                if node.get('groups'):
                    # Ya tiene sus grupos (p. ej. Dirección de factura, solo con *Direcciones de clientes*): pisarlos
                    # se los mostraba a un administrador aunque Odoo no. Se envuelve en un <t>, así hacen falta los
                    # dos; Odoo saca el <t> al armar la vista y la estructura queda igual.
                    envoltorio = etree.Element('t', groups=GRUPO_ADMIN)
                    node.addprevious(envoltorio)
                    envoltorio.append(node)
                else:
                    node.set('groups', GRUPO_ADMIN)
        return arch, view


class ResPartnerInterfaz(models.Model):
    """Ficha del contacto sin lo que no se usa."""
    _inherit = 'res.partner'

    @api.model
    def _concesionarios_solo_admin(self):
        """@return Lo reservado para administradores en la ficha del contacto."""
        elementos = super()._concesionarios_solo_admin()
        elementos['form'] = [*elementos.get('form', ()), *CONTACTO_SOLO_ADMIN]
        return elementos


class IrUiMenu(models.Model):
    """Menú (`ir.ui.menu`) sin lo reservado para los administradores."""
    _inherit = 'ir.ui.menu'

    @api.model
    def _concesionarios_menus_solo_admin(self):
        """Identificadores de los menús que solo ven los administradores.

        Para ocultar un menú, extender este método y sumar su identificador. Ocultar un menú oculta sus submenús.

        @return Lista de xmlids de ir.ui.menu.
        """
        return list(MENUS_SOLO_ADMIN)

    def _concesionarios_menus_ocultos_ids(self):
        """Ids de los menús que el usuario actual no ve y que están instalados.

        @return Lista de ids de ir.ui.menu (vacía para un administrador).
        """
        if self.env.user.has_group(GRUPO_ADMIN):
            return []
        menus = (self.env.ref(xmlid, raise_if_not_found=False) for xmlid in self._concesionarios_menus_solo_admin())
        return [menu.id for menu in menus if menu]

    def _load_menus_blacklist(self):
        """Menús que no se cargan en el cliente web: los de Odoo más los reservados para administradores.

        @return Lista de ids de ir.ui.menu.
        """
        return super()._load_menus_blacklist() + self._concesionarios_menus_ocultos_ids()

    @api.model
    def get_user_roots(self):
        """Apps del usuario, sin las reservadas para administradores.

        Las páginas del sitio web le arman a un usuario interno el menú de apps con esta lista y buscan cada app
        entre los menús cargados: si una app está acá pero no se cargó, la página da error.

        @return ir.ui.menu raíz visibles para el usuario.
        """
        ocultos = self._concesionarios_menus_ocultos_ids()
        return super().get_user_roots().filtered(lambda menu: menu.id not in ocultos)
