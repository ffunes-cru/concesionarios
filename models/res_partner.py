"""El concesionario es la empresa (`res.partner`) marcada como tal.

Es el único registro del concesionario para todos los módulos (cotizador, posventa): guarda la marca, el código
de cliente SAP y el supervisor de zona, y tiene un equipo de ventas propio.

Pertenece a un concesionario (res.users._concesionarios()) quien:
- tiene un contacto que es la empresa o cuelga de ella, o
- es líder o miembro de su equipo de ventas.

Las reglas de acceso de cada módulo tienen que usar esa misma definición.
"""
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError

## Campos del contacto que cambian a qué concesionario pertenece un usuario.
CAMPOS_PERTENENCIA = ('parent_id', 'is_company', 'es_concesionario')
## Campos que solo cambia el Administrador de Concesionarios.
CAMPOS_ADMIN = ('es_concesionario', 'codigo_sap', 'concesionario_supervisor_id')


class ResPartner(models.Model):
    """Empresa que puede ser un concesionario."""
    _inherit = 'res.partner'

    es_concesionario = fields.Boolean(
        string='Es Concesionario', index=True, copy=False, tracking=True,
        help='La empresa es un concesionario. Al marcarla se crea su equipo de ventas.')
    codigo_sap = fields.Char(
        string='Código de Cliente SAP', copy=False, tracking=True,
        help='Número de cliente en SAP (hasta 10 dígitos). Con este código se filtran sus datos en SAP: un '
             'código equivocado mostraría los de otro cliente.')
    concesionario_supervisor_id = fields.Many2one(
        'res.users', string='Supervisor de Zona', tracking=True, domain=[('share', '=', False)],
        help='Usuario de la empresa que supervisa a este concesionario. La zona son los concesionarios con el '
             'mismo supervisor.')
    concesionario_equipo_ids = fields.One2many('crm.team', 'concesionario_id', string='Equipos de Ventas')
    concesionario_equipo_id = fields.Many2one(
        'crm.team', string='Equipo de Ventas', compute='_compute_concesionario_equipo_id',
        help='Equipo de ventas del concesionario: su líder es el usuario administrador del concesionario y sus '
             'miembros, los vendedores.')

    @api.depends('concesionario_equipo_ids')
    def _compute_concesionario_equipo_id(self):
        """El equipo del concesionario (tiene uno solo)."""
        for partner in self:
            partner.concesionario_equipo_id = partner.concesionario_equipo_ids[:1]

    @api.constrains('es_concesionario', 'is_company', 'parent_id')
    def _check_concesionario_es_empresa(self):
        """Un concesionario es una empresa, no un contacto de otra.

        @throws ValidationError Si se marca un contacto o una persona.
        """
        for partner in self.filtered('es_concesionario'):
            if partner.parent_id or not partner.is_company:
                raise ValidationError(_("Un concesionario tiene que ser una empresa, no un contacto: %s", partner.name))

    @api.constrains('codigo_sap')
    def _check_codigo_sap(self):
        """El código de cliente SAP son hasta 10 dígitos y no se repite.

        @throws ValidationError Si no es un número de hasta 10 dígitos o ya lo tiene otro contacto.
        """
        for partner in self.filtered('codigo_sap'):
            codigo = partner._codigo_sap_completo()
            if not codigo:
                raise ValidationError(_("El código de cliente SAP son hasta 10 dígitos: %s", partner.codigo_sap))
            otros = self.with_context(active_test=False).sudo().search(
                [('codigo_sap', '!=', False), ('id', '!=', partner.id)])
            repetido = otros.filtered(lambda otro: otro._codigo_sap_completo() == codigo)[:1]
            if repetido:
                raise ValidationError(_("El código de cliente SAP %(codigo)s ya lo tiene %(otro)s.",
                                        codigo=partner.codigo_sap, otro=repetido.name))

    def _codigo_sap_completo(self):
        """Código de cliente como lo guarda SAP.

        @return 10 dígitos con ceros a la izquierda; '' si falta o no es válido.
        """
        self.ensure_one()
        codigo = (self.codigo_sap or '').strip()
        return codigo.zfill(10) if codigo.isdigit() and len(codigo) <= 10 else ''

    def _check_concesionario_admin(self, vals):
        """Solo el Administrador de Concesionarios marca un concesionario o cambia su código SAP o su supervisor.

        @param vals Valores de create() o write().
        @throws AccessError Si otro usuario cambia esos campos.
        """
        if self.env.su or self.env.user.has_group('concesionarios.group_concesionarios_admin'):
            return
        if any(vals.get(campo) for campo in CAMPOS_ADMIN) or (self and any(campo in vals for campo in CAMPOS_ADMIN)):
            raise AccessError(_("Solo el Administrador de Concesionarios cambia la marca de concesionario, el "
                                "código de cliente SAP y el supervisor de zona."))

    @api.model_create_multi
    def create(self, vals_list):
        """Crea contactos; los concesionarios nacen con su equipo de ventas.

        @param vals_list Lista de diccionarios de valores.
        @return Los contactos creados.
        @throws AccessError Si un usuario sin permiso marca un concesionario.
        """
        for vals in vals_list:
            self.browse()._check_concesionario_admin(vals)
        partners = super().create(vals_list)
        partners._concesionario_crear_equipo()
        partners.filtered('parent_id').user_ids._concesionario_sumar_al_equipo()
        return partners

    def write(self, vals):
        """Escribe; mantiene el equipo de ventas del concesionario y sus miembros.

        - Al marcar la empresa se crea su equipo; al renombrarla, el equipo que llevaba su nombre lo sigue.
        - Un usuario interno cuyo contacto pasa a colgar de un concesionario se suma a su equipo.

        @param vals Valores a escribir.
        @return True.
        @throws AccessError Si un usuario sin permiso cambia los campos del concesionario.
        """
        self._check_concesionario_admin(vals)
        nombres = {partner: partner.name for partner in self} if 'name' in vals else {}
        res = super().write(vals)
        if vals.get('es_concesionario'):
            self._concesionario_crear_equipo()
        for partner, nombre in nombres.items():
            partner.sudo().concesionario_equipo_ids.filtered(lambda equipo: equipo.name == nombre).name = partner.name
        if vals.get('parent_id') or vals.get('es_concesionario'):
            (self | self.child_ids).user_ids._concesionario_sumar_al_equipo()
        if any(campo in vals for campo in CAMPOS_PERTENENCIA):
            # Las ir.rule comparan con la empresa del contacto del usuario y Odoo guarda el dominio ya evaluado:
            # sin esto, un contacto que cambia de empresa seguiría viendo lo de la anterior
            self.env.registry.clear_cache()
        return res

    def _concesionario_crear_equipo(self):
        """Crea el equipo de ventas de los concesionarios que todavía no lo tienen (con sudo)."""
        Team = self.env['crm.team'].sudo()
        for partner in self.sudo().filtered(lambda p: p.es_concesionario and not p.concesionario_equipo_ids):
            Team.create({
                'name': partner.name,
                'concesionario_id': partner.id,
                'user_id': False,
                'company_id': partner.company_id.id,
            })
