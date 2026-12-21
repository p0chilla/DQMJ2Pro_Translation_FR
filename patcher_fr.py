#!/usr/bin/env python3
"""Patcher de la traduction française de Dragon Quest Monsters: Joker 2 Professional.

Lancé sans argument (ou par double-clic sur Patcher_FR.bat), il pose les
questions dans le terminal : ROM d'origine, nom de la ROM à écrire, options.

Il prend VOTRE ROM japonaise (non modifiée) et produit la ROM traduite :
  - textes (dialogues, menus) en français ;
  - images en français (RATÉ!, Menu, NOUVEAU, RANG D'ÉQUIPE, ÉQUIPE / RÉSERVE…) ;
  - écran de remerciements au démarrage ;
  - patch anti-piratage (jouable sur vraie DS / 3DS).

Exemples en ligne de commande :
  python patcher_fr.py "Joker 2 Professional (J).nds"
  python patcher_fr.py rom.nds -o DQMJ2Pro_FR.nds --xp 2
  python patcher_fr.py rom.nds --sans-syntheses --sans-suffixe-x

Prérequis : Python 3.10 ou plus récent ; ndstool (fourni dans Database/ sous
Windows, sinon à installer et à mettre dans le PATH).
"""
import argparse
import hashlib
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent
GUI = RACINE / 'Database' / 'GUI_Patcher' / 'GUI'
CODE_JEU = b'B2JJ'          # code produit de la version japonaise
SHA1_ORIGINE = '602d6271c9993072cdcfb2d60958cb7b5f534b2a'   # dump japonais propre (256 Mo)
TAILLE_ORIGINE = 268435456


def code_rom(rom: Path):
    try:
        with rom.open('rb') as f:
            entete = f.read(0x10)
        return entete[0x0C:0x10]
    except OSError:
        return b''


def verifier_rom(rom: Path):
    if not rom.is_file():
        sys.exit(f'ROM introuvable : {rom}')
    code = code_rom(rom)
    if code != CODE_JEU:
        sys.exit(f'Cette ROM n\'est pas Joker 2 Professional japonais '
                 f'(code {code.decode("ascii", "replace") or "?"}, attendu B2JJ).')
    print(f'ROM : {rom.name}  ({rom.stat().st_size / 1048576:.1f} Mo, code B2JJ)')


def est_originale(rom: Path):
    """Vrai si c'est exactement le dump japonais connu (calcul seulement si la taille colle)."""
    try:
        if rom.stat().st_size != TAILLE_ORIGINE:
            return False
        h = hashlib.sha1()
        with rom.open('rb') as f:
            for bloc in iter(lambda: f.read(1 << 22), b''):
                h.update(bloc)
        return h.hexdigest() == SHA1_ORIGINE
    except OSError:
        return False


# ── Mode interactif ──────────────────────────────────────────────────────────

def _chemin(texte):
    return Path(texte.strip().strip('"').strip("'").strip()).expanduser()


def _oui_non(question, defaut):
    suffixe = '[O/n]' if defaut else '[o/N]'
    while True:
        r = input(f'  {question} {suffixe} : ').strip().lower()
        if not r:
            return defaut
        if r in ('o', 'oui', 'y', 'yes'):
            return True
        if r in ('n', 'non', 'no'):
            return False
        print('    Répondez o (oui) ou n (non).')


def _nombre(question, defaut, type_, mini, maxi):
    while True:
        r = input(f'  {question} [{defaut}] : ').strip().replace(',', '.')
        if not r:
            return defaut
        try:
            v = type_(r)
        except ValueError:
            print('    Nombre invalide.'); continue
        if mini <= v <= maxi:
            return v
        print(f'    Entre {mini} et {maxi}.')


def _choisir_rom():
    vus, roms = set(), []
    for dossier in (Path.cwd(), RACINE):
        for p in sorted(dossier.glob('*.nds')):
            if p.resolve() not in vus and code_rom(p) == CODE_JEU and est_originale(p):
                vus.add(p.resolve()); roms.append(p.resolve())
    print('1) ROM japonaise d\'origine')
    if roms:
        noms = [p.name for p in roms]
        for i, p in enumerate(roms, 1):
            print(f'   {i}. {p.name}' + (f'   ({p.parent})' if noms.count(p.name) > 1 else ''))
        print('   (tapez son numéro, ou glissez-déposez / collez le chemin d\'une autre ROM)')
    else:
        print('   Glissez-déposez la ROM .nds dans cette fenêtre, ou collez son chemin.')
    while True:
        r = input('  ROM : ').strip()
        if not r:
            if len(roms) == 1:
                return roms[0]
            continue
        if r.isdigit() and roms and 1 <= int(r) <= len(roms):
            return roms[int(r) - 1]
        p = _chemin(r).resolve()
        if not p.is_file():
            print('    Fichier introuvable.'); continue
        if code_rom(p) != CODE_JEU:
            print('    Ce n\'est pas la ROM japonaise de Joker 2 Professional (code B2JJ).'); continue
        if not est_originale(p):
            print('    Attention : cette ROM ne correspond pas au dump japonais d\'origine connu')
            print('    (déjà patchée ? autre dump ?). Le résultat peut être incorrect.')
            if not _oui_non('Continuer quand même ?', False):
                continue
        return p


def interactif():
    print('=' * 64)
    print('  Dragon Quest Monsters Joker 2 Professional - patch français')
    print('=' * 64)
    print('Appuyez sur Entrée pour garder la valeur proposée entre crochets.\n')

    rom = _choisir_rom()
    print(f'  -> {rom}\n')

    print('2) ROM à écrire')
    defaut = rom.with_name('DQMJ2Pro_FR.nds')
    while True:
        r = input(f'  Nom ou chemin [{defaut.name}] : ').strip()
        sortie = defaut if not r else _chemin(r)
        if not sortie.is_absolute():
            sortie = rom.parent / sortie
        if sortie.suffix.lower() != '.nds':
            sortie = sortie.with_name(sortie.name + '.nds')
        sortie = sortie.resolve()
        if sortie == rom:
            print('    Ne pas écraser la ROM d\'origine : choisissez un autre nom.'); continue
        if sortie.exists() and not _oui_non(f'{sortie.name} existe déjà, le remplacer ?', False):
            continue
        break
    print(f'  -> {sortie}\n')

    print('3) Options')
    o = {}
    o['synth'] = _oui_non('Ajouter les nouvelles recettes de synthèse ?', True)
    o['suffixe'] = _oui_non('Afficher X / XY après le nom du monstre ?', True)
    o['genre'] = _oui_non('Remplacer les icônes de genre par la polarité +/- ?', True)
    o['polarite'] = _oui_non('Supprimer l\'obligation de polarités opposées pour synthétiser ?', False)
    o['offense'] = _oui_non('Pouvoir dresser un monstre même après l\'avoir vexé ?', False)
    o['penalite'] = _oui_non('Supprimer la baisse de dressage pour une espèce déjà possédée ?', False)
    xp = _nombre('Multiplicateur d\'expérience (1 = normal)', 1.0, float, 0.1, 100.0)
    niv = _nombre('Niveau minimum pour synthétiser (10 = normal)', 10, int, 1, 99)
    o['anti'] = _oui_non('Appliquer le patch anti-piratage (conseillé) ?', True)

    args = [str(rom), '-o', str(sortie)]
    if not o['synth']: args.append('--sans-syntheses')
    if not o['suffixe']: args.append('--sans-suffixe-x')
    if not o['genre']: args.append('--sans-icones-genre')
    if o['polarite']: args.append('--polarite-synthese')
    if o['offense']: args.append('--dressage-offensif')
    if o['penalite']: args.append('--dressage-penalite')
    if xp != 1.0: args += ['--xp', str(xp)]
    if niv != 10: args += ['--niveau-synthese', str(niv)]
    if not o['anti']: args.append('--sans-anti-piratage')

    print('\nRécapitulatif :')
    print(f'  ROM d\'origine : {rom.name}')
    print(f'  ROM écrite    : {sortie}')
    print(f'  Options       : {" ".join(args[3:]) or "par défaut"}')
    if not _oui_non('Lancer le patch ?', True):
        print('Annulé.'); return
    print()
    main(args)


# ── Ligne de commande ────────────────────────────────────────────────────────

def main(argv=None):
    ap = argparse.ArgumentParser(
        description='Patcher de la traduction française de DQM Joker 2 Professional. '
                    'Sans argument : mode interactif.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='Exemples' + __doc__.split('Exemples')[1])
    ap.add_argument('rom', help='ROM japonaise d\'origine (.nds)')
    ap.add_argument('-o', '--sortie', help='ROM produite (défaut : DQMJ2Pro_FR.nds à côté de la ROM)')
    ap.add_argument('--xp', type=float, metavar='N', help='multiplicateur d\'expérience (ex. 2)')
    ap.add_argument('--niveau-synthese', type=int, metavar='N',
                    help='niveau minimum pour synthétiser (10 dans le jeu)')
    ap.add_argument('--polarite-synthese', action='store_true',
                    help='synthèse possible sans polarités opposées')
    ap.add_argument('--dressage-offensif', action='store_true',
                    help='un monstre vexé peut quand même être dressé')
    ap.add_argument('--dressage-penalite', action='store_true',
                    help='pas de baisse de dressage pour une espèce déjà possédée')
    ap.add_argument('--sans-syntheses', '--sans-synthèses', dest='sans_synth', action='store_true',
                    help='ne pas ajouter les nouvelles recettes de synthèse')
    ap.add_argument('--sans-suffixe-x', action='store_true', help='ne pas placer X / XY après le nom')
    ap.add_argument('--sans-icones-genre', action='store_true', help='garder les icônes de genre d\'origine')
    ap.add_argument('--sans-anti-piratage', action='store_true', help='ne pas appliquer le patch anti-piratage')
    ap.add_argument('--garder-travail', action='store_true', help='conserver le dossier de travail')
    a = ap.parse_args(argv)

    rom = Path(a.rom).resolve()
    verifier_rom(rom)
    sortie = Path(a.sortie).resolve() if a.sortie else rom.with_name('DQMJ2Pro_FR.nds')
    if sortie == rom:
        sys.exit('La ROM produite ne doit pas écraser la ROM d\'origine.')

    args = ['--rom', str(rom), '--output', str(sortie), '--repo', str(RACINE),
            '--work', str(sortie.parent / 'DQMJ2Pro_FR_travail')]
    if not a.sans_anti_piratage: args.append('--anti-piracy')
    if not a.sans_synth: args.append('--new-synths')
    if not a.sans_suffixe_x: args.append('--xvariant-suffix')
    if not a.sans_icones_genre: args.append('--gender-icons')
    if a.xp is not None: args += ['--xp-mult', str(a.xp)]
    if a.niveau_synthese is not None: args += ['--synthesis-level', str(a.niveau_synthese)]
    if a.polarite_synthese: args.append('--synthesis-polarity')
    if a.dressage_offensif: args.append('--scout-offense')
    if a.dressage_penalite: args.append('--scout-penalty')
    if a.garder_travail: args.append('--keep-work')

    # Le dépôt fournit blz_win.exe ; les outils cherchent Pro_Tools/blz.exe.
    blz = RACINE / 'Pro_Tools' / 'blz.exe'
    if sys.platform == 'win32' and not blz.exists() and (RACINE / 'Pro_Tools' / 'blz_win.exe').exists():
        import shutil
        shutil.copy2(RACINE / 'Pro_Tools' / 'blz_win.exe', blz)

    sys.path.insert(0, str(GUI))
    import gui_backend
    gui_backend.main(args)

    h = hashlib.sha1(sortie.read_bytes()).hexdigest()
    print(f'\nTerminé : {sortie}\nSHA-1 : {h}')


if __name__ == '__main__':
    if len(sys.argv) > 1:
        main()
    else:
        try:
            interactif()
        except (KeyboardInterrupt, EOFError):
            print('\nAnnulé.')
        except SystemExit as e:
            if e.code not in (None, 0):
                print(f'\nERREUR : {e.code}')
        except Exception as e:
            print(f'\nERREUR : {e!r}')
        input('\nAppuyez sur Entrée pour fermer...')
