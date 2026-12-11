{
    'name': 'Concesionarios',
    'summary': 'El concesionario es la empresa: marca, código SAP, supervisor de zona y su equipo de ventas',
    'version': '19.0.1.2.0',
    'category': 'Sales',
    'license': 'LGPL-3',
    'author': 'Franco Funes',
    'depends': ['sales_team'],
    'data': [
        'security/concesionarios_security.xml',
        'views/res_partner_views.xml',
        'views/crm_team_views.xml',
    ],
    'installable': True,
    'application': False,
}
