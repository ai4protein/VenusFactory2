"""Pin study code, assumptions and the authorized restricted client before generation one."""
import sys

import editions as e
from editions import HERE, need, read, pack, sha
import schedule
import access_contract as prior


BASE = "3deffb3a17339f868ebefb8dda03d3e83164a56b96d44ac1d4881aaf6fa6630a"
ENTRY = "433be6a77dca8bb570a71ea455305ed81fefc2313e7697b7418b86e9c176f478"
AUDIT = HERE/"admission.json"
PRACTICE = HERE/"simulation.json"
LOCK = HERE/"design.lock"
FILES = (
    "QUESTION.md","DESIGN.md","COHORT.md","ADMISSION.md","admission.json",
    "HYPOTHESES.md","WRITING.md","writer.md","editions.py","allocation.py","intake.py",
    "reference.py","independent.py","admission.py","test_admission.py","schedule.py",
    "feedback.py","edition_oracle.py","compose.py","dispatch.py","consumption.py","plan.py",
    "simulation.py","test_writing.py","test_consumption.py",
)


def sources():
    e.verify_dependencies()
    reference = e.document(prior.LOCK,BASE)
    need(reference["inputs"] == prior.sources())
    dependencies = reference["inputs"]
    need(prior.ENGINE == e.RUNTIME and prior.HERE == e.OLDER)
    need((reference["requested"],reference["effort"]) == ("gpt-6.3-astra","ultra"))
    need((reference["batch"],reference["seconds"],reference["input_bytes"],
          reference["reply_chars"]) == (3,1200,24000,8000))
    names = [*(HERE/f for f in FILES), *e.sources(), e.RUNTIME/"dated_review.py",
             e.ROOT/"tests/rsi/test_dated_review.py",e.OLDER/"test_forecasts.py"]
    need(len(set(names)) == len(names))
    return dict(files=e.ledger(names), inherited=BASE, runtime=dependencies["runtime"],
                restricted=dependencies["restricted"])


def protocol(trial):
    data = e.document(AUDIT,ENTRY)
    need(data["eligible"] is True and data["writer_requests"] == data["future_outcomes"] == 0)
    need(data["design"] == sha(read(HERE/"DESIGN.md")))
    levels = data["outcomes"]
    for name,n in zip(e.QUEUE,e.SIZES,strict=True):
        need(sum(levels[name].values()) == n)
        if name != "library":
            need(min(levels[name].values()) >= (16 if name == "fit" else 6))
    evidence = data["conditions"]["teaching"]
    for event in ("install_benefit","install_harm","return_benefit","return_harm"):
        values = [evidence[name]["events"][event] for name in e.WAVES]
        need(sum(values) >= 12 and sum(v > 0 for v in values) >= 3)
    demo = e.document(PRACTICE,trial)
    pins = sources()
    need(pins == demo["sources"] and demo["synthetic"] is True and demo["requests"] == 0)
    need(demo["verified"] == demo["generated"] == schedule.COUNT)
    order = [schedule.groups(g) for g in schedule.ROUNDS]
    need([len(stage)*3 for stage in order] == [12,36,36,48,48])
    need(sum(map(len,order))*3 == 180 == schedule.COUNT)
    return dict(inputs=pins,audit=ENTRY,practice=trial,order=order,blocks=12,slots=180,
                requested="gpt-6.3-astra",effort="ultra",seconds=1200,batch=3,
                input_bytes=24000,reply_chars=8000)


def locked(token):
    actual = e.document(LOCK,token)
    need(actual == protocol(actual["practice"]),"schedule or implementation changed")
    return actual


def files(g):
    schedule.arms(g)
    return tuple(HERE/f"{name}_g{g}.{kind}" for name,kind in (
        ("packet","lock"),("charges","json"),("delivery","lock"),("verified","lock"),
    ))


def root(g):
    schedule.arms(g)
    return e.private()/f"editions_g{g}"


def messages(g):
    schedule.arms(g)
    return e.private()/f"messages_g{g}.json"


def clear(g):
    schedule.arms(g)
    for j in range(g,6):
        for path in (root(j), messages(j), *files(j)):
            need(not path.exists() and not path.is_symlink(),"previously reserved or generated")
    need(not (HERE/"prediction.lock").exists())


def opening(value):
    file = HERE/"writer.md"
    key = value["inputs"]["files"][file.relative_to(e.ROOT).as_posix()]
    return read(file,key).decode("ascii")


def save(path, data, create):
    value = pack(data)
    if create:
        return e.put(path,value)
    need(read(path) == value,"changed projection")
    return sha(value)


if __name__ == "__main__":
    sys.addaudithook(e.offline)
    need(len(sys.argv) == 3 and sys.argv[1] in ("--record","--check"))
    if sys.argv[1] == "--record":
        clear(1)
    print("design",save(LOCK,protocol(schedule.digest(sys.argv[2])),sys.argv[1]=="--record"))
