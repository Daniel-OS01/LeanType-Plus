# גרסאות אוטומטיות של ה-fork

`.github/workflows/fork-release.yml` בודק כל 6 שעות אם יצאה גרסה יציבה חדשה של [LeanType](https://github.com/LeanBitLab/LeanType). אם יצאה, הוא:

1. ממזג אותה עם השינויים של ה-fork.
2. בודק שאף שורה ששונתה ב-fork לא נעלמה במיזוג.
3. מריץ את הבדיקות שהמקור מריץ, ועוד כל בדיקה שנוספה או השתנתה ב-fork.
4. בונה APK, חותם אותו במפתח הקבוע, ומוודא שהחתימה זהה לגרסה הקודמת.
5. רק אז מעדכן את `main` ומפרסם release.

גם שינוי באפליקציה שמתמזג ל-`main` מוציא גרסה. גרסאות beta של המקור לא נכנסות.

אם שלב נכשל לא יוצאת גרסה, ונפתח issue בשם "Automatic LeanType release failed" עם הסיבה.

## מה שונה ב-APK

- מזהה האפליקציה: `com.leanbitlab.leantype.dean`. הוא מותקן ליד LeanType הרשמי ולא במקומו.
- שם: LeanType Dean.
- מספר גרסה: `4.4.7.2` הוא הגרסה השנייה של ה-fork על בסיס 4.4.7.
- בדיקת העדכונים שבתוך האפליקציה פונה ל-releases של ה-fork.

שלושת הראשונים מוגדרים ב-`fork.init.gradle` וב-`res/`, בלי לגעת ב-`app/build.gradle.kts`, שמשתנה בכל גרסה של המקור.

## מה שונה בהתנהגות

שינויים של ה-fork בקוד האפליקציה. הרשימה המלאה של כל גרסה מופיעה בהערות ה-release.

- **למידה של צמדי מילים** (#3): צמד נלמד גם אחרי `@שם`, אחרי מילה משפה אחרת ואחרי מילה באות גדולה. ביטול תיקון ומחיקת מילה כבר לא מוחקים את כל מה שנלמד איתה.
- **Text expander** (#1): טקסט ארוך מהלוח נכנס בשלמותו.
- **עוצמה יציבה של מילים שנלמדו** (#6, מגרסה 4.4.6.2): הסכום הכולל של היסטוריית ההקלדה נספר נכון. לפני כן מילה שנלמדה הייתה חזקה מאוד מיד אחרי GC ונחלשה תוך כדי הקלדה. הקוד ב-`app/src/main/jni`, עם שתי בדיקות ב-`tests/dictionary/structure/v4/content/language_model_dict_content_test.cpp`.
- **תיקון מילים ארוכות משובשות** (#7, מגרסה 4.4.6.3): מילה לא מוכרת של 6 אותיות ומעלה מתוקנת גם מתחת לסף התיקון, כשההצעה הראשונה רחוקה מאוד מהשנייה (`ClearLead.kt`). מתג: Text correction, ואז Correct garbled long words, דלוק כברירת מחדל. מפתח ההגדרה: `auto_correct_clear_lead`.

## בדיקה של שינוי לפני מיזוג

ה-workflow של המקור לבדיקת PR (Test build) כבוי ב-fork, ולכן PR לא נבדק מעצמו. כדי לבדוק branch לפני המיזוג מריצים עליו את Fork release עם `force` ו-`dry_run`:

```bash
gh api -X POST repos/Daniel-OS01/LeanType-Plus/actions/workflows/fork-release.yml/dispatches \
  -f ref=<branch> -F 'inputs[force]=true' -F 'inputs[dry_run]=true'
```

ההרצה מריצה את בדיקות היחידה (של המקור, ועוד כל בדיקה שה-branch מוסיף או משנה) ובונה APK. היא לא מפרסמת כלום: פרסום קורה רק מ-`main`.

הבדיקות של הקוד ה-native (`app/src/main/jni/tests`) לא רצות באף workflow. מריצים אותן על Linux עם g++, למשל עם `scripts/native/native_test.sh` של ה-skill `leantype`.

שינוי ב-README הזה לא מוציא גרסה. שינוי תחת `app/` כן.

## הגדרה חד-פעמית

במחשב שבו `gh` מחובר לחשבון שמנהל את ה-fork:

```bash
bash tools/fork/setup_signing.sh
```

הסקריפט יוצר מפתח חתימה ו-deploy key, שומר אותם ב-`~/.secrets/leantype-fork`, מכניס אותם ל-secrets של ה-repo ומפעיל Issues. הוא גם מכבה את Build Release APKs של המקור, שמוציא כאן רק קבצים לא חתומים שאי אפשר להתקין. **צריך לגבות את התיקייה הזאת.** בלי המפתח אי אפשר להתקין עדכון מעל האפליקציה הקיימת. עד שההגדרה נעשית, ה-workflow רק בודק ובונה.

ה-deploy key נדרש כי ל-token הרגיל של workflow אסור לדחוף commits שמשנים קובצי workflow, וגרסאות של המקור עושות את זה לעיתים קרובות.

## כשיש conflict

```bash
git fetch --tags https://github.com/LeanBitLab/LeanType main
git switch -c merge-upstream origin/main
git merge v4.4.7        # הגרסה שמופיעה ב-issue
# פותרים את הקבצים שמופיעים ב-issue, ואז PR ל-main
```

את ה-PR ממזגים ב-**merge commit**, לא ב-squash: אחרי squash ‏git לא יודע שהגרסה כבר בפנים, וה-conflict יחזור. אחרי המיזוג יוצאת גרסה וה-issue נסגר.

אותו תהליך מתאים כשה-issue אומר ששורות נעלמו, למשל כי המקור אימץ את השינוי.

## הרצה ידנית

Actions, ואז Fork release, ואז Run workflow. `dry_run` בונה בלי לפרסם, `force` מוציא גרסה גם בלי שינוי.

GitHub מכבה הרצות מתוזמנות ב-repo ציבורי אחרי 60 יום בלי פעילות. אם זה קורה: Actions, ואז Fork release, ואז Enable workflow.

בדיקות של הסקריפט: `python3 tools/fork/test_release.py`
