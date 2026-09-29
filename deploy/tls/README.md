# Certificados del piloto

Coloque `fullchain.pem` y `privkey.pem` en este directorio antes de iniciar el perfil de producción. No agregue las claves privadas a Git. Limite su lectura al operador del despliegue y configure la renovación del certificado en el host. El proxy Nginx solo admite TLS 1.2 y 1.3.
