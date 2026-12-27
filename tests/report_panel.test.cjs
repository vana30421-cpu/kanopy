// #78: панель «Итоги дня» должна показывать задачи со сроком сегодня и просроченные.
// Проверка статическая: блоки есть в панели, а ключи отдаёт /api/report/daily.
const fs = require("fs");
const path = require("path");

const root = path.join(__dirname, "..");
const ui = fs.readFileSync(path.join(root, "static", "utils.js"), "utf8");
const rep = fs.readFileSync(path.join(root, "kanopy", "reports.py"), "utf8");

let pass = 0, fail = 0;
const check = (name, cond) => { if (cond) { pass++; console.log("PASS: " + name); } else { fail++; console.log("FAIL: " + name); } };

check("в начале отчёта доход за вчера", ui.indexOf("Доход за вчера") !== -1);
check("есть блок «Срок сегодня»", ui.indexOf("Срок сегодня") !== -1);
check("есть блок «Просрочено»", ui.indexOf("Просрочено") !== -1);
check("блоки берут due_today", ui.indexOf("r.due_today || []") !== -1);
check("блоки берут overdue", ui.indexOf("r.overdue || []") !== -1);
check("API отдаёт due_today", rep.indexOf("'due_today': due_today") !== -1);
check("API отдаёт overdue", rep.indexOf("'overdue': overdue") !== -1);
check("API отдаёт детали задачи (item)", /def item\(/.test(rep));

console.log("\nReport panel tests: " + pass + " passed, " + fail + " failed");
process.exit(fail === 0 ? 0 : 1);
