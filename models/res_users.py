"""Usuarios: a qué concesionarios pertenece cada uno."""
from odoo import api, models


class ResUsers(models.Model):
    """Usuario (`res.users`) y sus concesionarios."""
    _inherit = 'res.users'

    def _concesionarios(self):
        """Concesionarios a los que pertenece el usuario.

        Es **la** definición de pertenencia (ver models/res_partner.py): por contacto (el contacto del usuario es
        la empresa o cuelga de ella) o por equipo (líder o miembro del equipo de ventas del concesionario). Un
        usuario portal solo puede pertenecer por contacto.

        @return res.partner (empresas concesionarias), con sudo.
        """
        self.ensure_one()
        empresa = self.sudo().partner_id.commercial_partner_id
        equipos = self.env['crm.team'].sudo().search(['|', ('user_id', '=', self.id), ('member_ids', 'in', self.id)])
        return (empresa | equipos.concesionario_id).filtered('es_concesionario')

    def _concesionario_sumar_al_equipo(self):
        """Suma al equipo de su concesionario a los usuarios internos que pertenecen por contacto.

        Así pertenecer a la empresa y al equipo es lo mismo para quien usa los dos módulos. No toca a quien ya es
        miembro de algún equipo (un vendedor de dos concesionarios se suma al segundo a mano, con *Membresías
        múltiples* activado en Ventas) ni a los usuarios portal.
        """
        Member = self.env['crm.team.member'].sudo()
        for user in self.sudo().filtered(lambda u: not u.share and u.active):
            empresa = user.partner_id.commercial_partner_id
            equipo = empresa.concesionario_equipo_ids[:1]
            if not empresa.es_concesionario or not equipo or equipo.user_id == user:
                continue
            if not Member.search_count([('user_id', '=', user.id)], limit=1):
                Member.create({'crm_team_id': equipo.id, 'user_id': user.id})

    def _concesionario_colgar_de_la_empresa(self):
        """El contacto de un usuario interno que pertenece a un concesionario por su equipo pasa a ser contacto de la
        empresa: los vendedores y el líder aparecen entre los contactos del concesionario.

        Es la otra mitad de _concesionario_sumar_al_equipo(): pertenecer al equipo y a la empresa es lo mismo. No
        toca un contacto que ya cuelga de una empresa (por ejemplo, la de Crucianelli), ni el de un usuario de dos
        concesionarios (no se elige uno), ni a los usuarios portal.

        @return Los usuarios cuyo contacto se colgó.
        """
        colgados = self.browse()
        for user in self.sudo().filtered(lambda u: not u.share and u.active):
            contacto = user.partner_id
            if contacto.parent_id or contacto.is_company:
                continue
            concesionarios = user._concesionarios()
            if len(concesionarios) == 1:
                contacto.parent_id = concesionarios
                colgados |= user
        return colgados

    def _concesionario_descolgar_de(self, concesionarios):
        """Al salir del equipo de un concesionario, el contacto deja de colgar de su empresa: si no, el usuario
        seguiría perteneciendo por contacto y conservaría el acceso (la otra mitad de
        _concesionario_colgar_de_la_empresa()). Solo si ya no es líder ni miembro activo de otro equipo de esa
        empresa. Si sigue en el equipo de un solo concesionario, pasa a colgar de ese.

        @param concesionarios res.partner (empresas) de los equipos que dejó.
        """
        Team = self.env['crm.team'].sudo()
        descolgados = self.browse()
        for user in self.sudo().filtered(lambda u: not u.share):
            contacto = user.partner_id
            if contacto.parent_id not in concesionarios:
                continue
            sigue = Team.search_count([('concesionario_id', '=', contacto.parent_id.id),
                                       '|', ('user_id', '=', user.id), ('member_ids', 'in', user.id)])
            if not sigue:
                contacto.parent_id = False
                descolgados |= user
        descolgados._concesionario_colgar_de_la_empresa()

    @api.model_create_multi
    def create(self, vals_list):
        """Crea usuarios; el interno cuyo contacto cuelga de un concesionario se suma a su equipo.

        @param vals_list Lista de diccionarios de valores.
        @return Los usuarios creados.
        """
        users = super().create(vals_list)
        users._concesionario_sumar_al_equipo()
        return users
