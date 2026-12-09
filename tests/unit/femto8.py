"""femto8 installed over USB, a cart sent to its data folder, played and left (tools/test_unit.py). With /FEMTO8 on the
card the browser starts there and lists the data folder's carts second; otherwise it starts in them. Expects
welcome.p8 to be the first cart in CARTS."""

CART = "/ENAGA/DATA/FEMTO8/CARTS/welcome.p8"


def run(u):
    u.step("a cart to the app's data folder, then the app")
    cart = (u.packages / "welcome.p8").read_bytes()
    u.client.send_file(cart, CART)
    u.check(u.client.file_info(CART) == (True, len(cart)), f"{CART} on the card")
    u.install_app("FEMTO8", "FEMTO8", run=True)
    u.wait(1.5)
    u.screen("browser")

    u.step("the cart chosen in the browser")
    start = u.mark()
    u.press("DOWN")
    u.wait(0.3)
    u.press("OK")
    u.wait(1.5)
    if not any("Loading" in line for line in u.log_seen[start:]):     # that was the folder: the cart is after /FEMTO8
        for key in ("DOWN", "DOWN", "OK"):
            u.press(key)
            u.wait(0.3)
    u.expect_log(r"^Loading /ENAGA/DATA/FEMTO8/CARTS", since=start)
    u.wait(2)
    playing = u.screen("playing")

    u.step("the pads and the keys")
    u.client.pad(1, 100)                                             # the upper row: X
    u.client.key("UP", True)
    u.wait(0.3)
    held = u.screen("held")
    u.client.release()
    u.check(held[66][23] != playing[66][23] or held[46][32] != playing[46][32], "UP lights its button")
    u.check(held[51][110] != playing[51][110], "a pad in the upper row lights X")

    u.step("the load, ten seconds in")
    u.wait(10)
    status = u.status()
    u.say("    " + ", ".join(f"{name} {status[name]}" for name in sorted(status) if name.startswith("AUDIO")))
    u.check(status["APP_STATUS"] == "APP RUNNING" and status["CRASH"] == "-", "still running")

    u.step("the pause menu")
    u.press("F5")
    u.wait(0.5)
    menu = u.screen("menu")
    u.wait(0.5)
    u.check(menu != playing and u.screen("menu-still") == menu, "F5 stops the cart and shows it")
    u.press("OK")
    u.wait(0.5)
    u.check(u.screen("after-menu") != menu, "continue goes on")
