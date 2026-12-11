"""Pantallas y menús sin lo que no se usa: reservado para los administradores."""
from lxml import etree

from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestInterfaz(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.comun = new_test_user(cls.env, login='comun_interfaz', groups='base.group_user,base.group_partner_manager')
        cls.admin = new_test_user(cls.env, login='admin_interfaz', groups='base.group_user,base.group_partner_manager,'
                                                                         'concesionarios.group_concesionarios_admin')

    def _ficha(self, usuario):
        vista = self.env['res.partner'].with_user(usuario).get_view(self.env.ref('base.view_partner_form').id, 'form')
        return etree.fromstring(vista['arch'])

    def test_la_ficha_del_contacto_sin_lo_que_no_se_usa(self):
        comun, admin = self._ficha(self.comun), self._ficha(self.admin)
        for campo in ('website', 'ref', 'industry_id', 'properties'):
            self.assertFalse([n for n in comun.xpath(f"//field[@name='{campo}']") if n.get('invisible') != 'True'], campo)
            self.assertTrue(admin.xpath(f"//field[@name='{campo}']"), campo)
        # Lo que se usa sigue estando
        for campo in ('name', 'email', 'phone', 'vat', 'city', 'category_id'):
            self.assertTrue(comun.xpath(f"//field[@name='{campo}']"), campo)

    def test_un_elemento_que_no_existe_se_ignora(self):
        """Una expresión de un módulo que no está instalado no rompe la vista."""
        Partner = self.env.registry['res.partner']
        original = Partner._concesionarios_solo_admin

        def con_uno_inexistente(self):
            elementos = original(self)
            elementos['form'] = [*elementos['form'], "//field[@name='campo_de_un_modulo_que_no_esta']"]
            return elementos
        self.patch(Partner, '_concesionarios_solo_admin', con_uno_inexistente)
        self.env.registry.clear_cache('templates')
        self.assertTrue(self._ficha(self.comun).xpath("//field[@name='name']"))

    def test_respeta_los_grupos_que_ya_tenia(self):
        """Lo que Odoo ya mostraba solo con un grupo sigue pidiéndolo: al administrador no se le muestra de más.

        Pasó con Dirección de factura y de entrega en la cotización, que Odoo muestra solo con *Direcciones de
        clientes*. Acá, la compañía del contacto, que Odoo muestra solo con varias compañías."""
        Partner = self.env.registry['res.partner']
        original = Partner._concesionarios_solo_admin

        def con_uno_que_tiene_grupos(self):
            elementos = original(self)
            elementos['form'] = [*elementos['form'], "//field[@name='company_id']"]
            return elementos
        def visible(arch):
            return [n for n in arch.xpath("//field[@name='company_id']") if n.get('invisible') not in ('True', '1')]
        self.assertFalse(visible(self._ficha(self.admin)), 'sin varias compañías')
        self.patch(Partner, '_concesionarios_solo_admin', con_uno_que_tiene_grupos)
        self.env.registry.clear_cache('templates')
        admin, comun = self._ficha(self.admin), self._ficha(self.comun)
        self.assertFalse(visible(admin), 'el administrador lo ve sin el grupo de Odoo')
        self.assertFalse(visible(comun))
        self.assertFalse(admin.xpath('//t[@groups]'), 'el envoltorio no queda en la vista')
        self.assertTrue(admin.xpath("//field[@name='name']"))

    def test_menus_reservados(self):
        Menu = self.env['ir.ui.menu']
        aplicaciones = self.env.ref('base.menu_management')
        self.assertIn(aplicaciones.id, Menu.with_user(self.comun)._concesionarios_menus_ocultos_ids())
        self.assertFalse(Menu.with_user(self.admin)._concesionarios_menus_ocultos_ids())
        self.assertNotIn(aplicaciones.id, Menu.with_user(self.comun).load_menus(False)['root']['children'])
        self.assertNotIn(aplicaciones, Menu.with_user(self.comun).get_user_roots())
