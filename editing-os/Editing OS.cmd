@echo off
rem Editing OS : lance le hub (http://localhost:4200) et l ouvre dans le navigateur.
rem Laisser cette fenetre ouverte : la fermer arrete le hub.
cd /d "%~dp0.."
start "" http://localhost:4200
npm run os
