"""El concesionario es la empresa: equipo de ventas automático, pertenencia y permisos."""
from psycopg2 import IntegrityError

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged
from odoo.tools import mute_logger


@tagged('post_install', '-at_install')
class TestConcesionarios(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Partner = cls.env['res.partner']
        cls.conce_a = Partner.create({'name': 'Concesionario A', 'is_company': True, 'es_concesionario': True})
        cls.conce_b = Partner.create({'name': 'Concesionario B', 'is_company': True, 'es_concesionario': True})
        cls.cliente = Partner.create({'name': 'Cliente común', 'is_company': True})

    def _usuario(self, login, empresa=None, grupos='base.group_user'):
        usuario = new_test_user(self.env, login=login, groups=grupos)
        if empresa:
            usuario.partner_id.parent_id = empresa
        return usuario

    def test_el_concesionario_nace_con_su_equipo(self):
        equipo = self.conce_a.concesionario_equipo_id
        self.assertEqual((equipo.name, equipo.concesionario_id, equipo.user_id.id), ('Concesionario A', self.conce_a, False))
        self.assertFalse(self.cliente.concesionario_equipo_id)
        # Marcar una empresa que ya existía también lo crea, una sola vez
        self.cliente.es_concesionario = True
        self.cliente.es_concesionario = True
        self.assertEqual(len(self.cliente.concesionario_equipo_ids), 1)
        # El equipo sigue el nombre de la empresa
        self.conce_a.name = 'Concesionario A SRL'
        self.assertEqual(equipo.name, 'Concesionario A SRL')
        with self.assertRaises(IntegrityError), mute_logger('odoo.sql_db'):
            self.env['crm.team'].create({'name': 'Otro', 'concesionario_id': self.conce_a.id})

    def test_un_concesionario_es_una_empresa(self):
        with self.assertRaises(ValidationError):
            self.env['res.partner'].create({'name': 'Persona', 'es_concesionario': True})
        with self.assertRaises(ValidationError):
            self.env['res.partner'].create({
                'name': 'Sucursal', 'is_company': True, 'parent_id': self.conce_a.id, 'es_concesionario': True})

    def test_codigo_sap(self):
        self.conce_a.codigo_sap = '1234'
        self.assertEqual(self.conce_a._codigo_sap_completo(), '0000001234')
        with self.assertRaises(ValidationError):
            self.conce_b.codigo_sap = '0000001234'
        with self.assertRaises(ValidationError):
            self.conce_b.codigo_sap = 'ABC'

    def test_pertenencia_por_contacto_y_por_equipo(self):
        vendedor = self._usuario('vendedor_a', self.conce_a)
        self.assertEqual(vendedor._concesionarios(), self.conce_a)
        # El usuario interno que cuelga de la empresa queda de miembro de su equipo
        self.assertIn(vendedor, self.conce_a.concesionario_equipo_id.member_ids)

        # Vendedor de dos concesionarios: cuelga de A y es miembro del equipo de B
        self.env['ir.config_parameter'].sudo().set_param('sales_team.membership_multi', True)
        self.env['crm.team.member'].create({
            'crm_team_id': self.conce_b.concesionario_equipo_id.id, 'user_id': vendedor.id})
        self.assertEqual(vendedor._concesionarios(), self.conce_a | self.conce_b)

        # El líder del equipo pertenece aunque su contacto no cuelgue de la empresa, y su contacto pasa a colgar
        lider = self._usuario('lider_b')
        self.conce_b.concesionario_equipo_id.user_id = lider
        self.assertEqual(lider._concesionarios(), self.conce_b)
        self.assertEqual(lider.partner_id.parent_id, self.conce_b)

        # Portal: solo por contacto, y no se suma a ningún equipo
        portal = self._usuario('portal_a', self.conce_a, grupos='base.group_portal')
        self.assertEqual(portal._concesionarios(), self.conce_a)
        self.assertNotIn(portal, self.conce_a.concesionario_equipo_id.member_ids)

        # Nadie más
        self.assertFalse(self._usuario('interno')._concesionarios())
        self.assertFalse(self._usuario('de_cliente', self.cliente)._concesionarios())

    def test_los_vendedores_son_contactos_del_concesionario(self):
        """Quien se suma al equipo de un concesionario aparece entre los contactos de la empresa."""
        vendedor = self._usuario('vendedor_equipo')
        self.env['crm.team.member'].create({'crm_team_id': self.conce_a.concesionario_equipo_id.id,
                                            'user_id': vendedor.id})
        self.assertEqual(vendedor.partner_id.parent_id, self.conce_a)
        self.assertIn(vendedor.partner_id, self.conce_a.child_ids)
        # Un contacto que ya es de otra empresa no se mueve
        de_crucianelli = self._usuario('de_crucianelli', self.cliente)
        self.env['crm.team.member'].create({'crm_team_id': self.conce_a.concesionario_equipo_id.id,
                                            'user_id': de_crucianelli.id})
        self.assertEqual(de_crucianelli.partner_id.parent_id, self.cliente)
        # De dos concesionarios: no se elige uno
        self.env['ir.config_parameter'].sudo().set_param('sales_team.membership_multi', True)
        doble = self._usuario('doble')
        self.conce_a.concesionario_equipo_id.user_id = doble
        self.env['crm.team.member'].create({'crm_team_id': self.conce_b.concesionario_equipo_id.id, 'user_id': doble.id})
        self.assertEqual(doble.partner_id.parent_id, self.conce_a)  # ya colgaba de A al hacerlo líder
        otro = self._usuario('doble_sin_empresa')
        self.env['crm.team.member'].create([
            {'crm_team_id': self.conce_a.concesionario_equipo_id.id, 'user_id': otro.id},
            {'crm_team_id': self.conce_b.concesionario_equipo_id.id, 'user_id': otro.id}])
        self.assertFalse(otro.partner_id.parent_id)
        # Al salir del equipo deja de ser contacto (si no, seguiría perteneciendo por contacto)
        self.conce_a.concesionario_equipo_id.crm_team_member_ids.filtered(lambda m: m.user_id == vendedor).unlink()
        self.assertFalse(vendedor.partner_id.parent_id)
        self.assertFalse(vendedor._concesionarios())
        self.assertEqual(de_crucianelli.partner_id.parent_id, self.cliente)  # no era del concesionario
        # Lo mismo al archivar la membresía o al dejar de ser líder
        archivado = self._usuario('archivado')
        miembro = self.env['crm.team.member'].create({'crm_team_id': self.conce_b.concesionario_equipo_id.id,
                                                      'user_id': archivado.id})
        self.assertEqual(archivado.partner_id.parent_id, self.conce_b)
        miembro.active = False
        self.assertFalse(archivado.partner_id.parent_id)
        nuevo_lider = self._usuario('nuevo_lider')
        self.conce_a.concesionario_equipo_id.user_id = nuevo_lider
        self.assertEqual(nuevo_lider.partner_id.parent_id, self.conce_a)
        self.assertEqual(doble.partner_id.parent_id, self.conce_b, 'dejó de ser líder de A: queda en B, su otro equipo')

        # Los que ya estaban (migración 19.0.1.2.0)
        viejo = self._usuario('viejo')
        self.env['crm.team.member'].create(
            {'crm_team_id': self.conce_b.concesionario_equipo_id.id, 'user_id': viejo.id})
        viejo.partner_id.parent_id = False
        self.assertEqual(self.env['res.users'].search([('share', '=', False)])._concesionario_colgar_de_la_empresa(), viejo)
        self.assertEqual(viejo.partner_id.parent_id, self.conce_b)

    def test_solo_el_administrador_marca_concesionarios(self):
        comun = self._usuario('comun', grupos='base.group_user,base.group_partner_manager')
        Partner = self.env['res.partner'].with_user(comun)
        with self.assertRaises(AccessError):
            Partner.create({'name': 'Trucho', 'is_company': True, 'es_concesionario': True})
        with self.assertRaises(AccessError):
            self.cliente.with_user(comun).write({'es_concesionario': True})
        with self.assertRaises(AccessError):
            self.conce_a.with_user(comun).write({'codigo_sap': '99'})
        self.conce_a.with_user(comun).write({'phone': '123'})  # el resto de la ficha, sí
        admin = self._usuario('admin_conce', grupos='base.group_user,base.group_partner_manager,'
                                                     'concesionarios.group_concesionarios_admin')
        nuevo = self.env['res.partner'].with_user(admin).create({
            'name': 'Nuevo', 'is_company': True, 'es_concesionario': True})
        self.assertTrue(nuevo.sudo().concesionario_equipo_id)
