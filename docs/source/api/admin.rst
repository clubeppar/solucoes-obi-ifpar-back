Admin API
==============

The admin account is defined only by the ``.env`` file: ``ADMIN_USERNAME``
(``admin`` if missing) and ``ADMIN_PASSWORD`` (required). To change them, edit
the ``.env`` and restart the server.

All admin routes(except :http:post:`/admin/login`) require an authorization token given by :http:post:`/admin/login` in the :http:header:`Authorization` header as ``Bearer <token>``

.. autoflask:: app:app
    :include-empty-docstring:
    :blueprints: admin
    