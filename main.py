from loguru import logger


def setup_logger(enable_file_logging: bool = True,
                 enable_debug: bool = False):
    # logger.remove()  # Remove default logger

    if enable_debug:
        logger.add(lambda msg: print(msg, end=''), level="DEBUG")
    if enable_file_logging:
        logger.add("logs/image-renamer.log", rotation="1 week",
                   retention="1 month", level="INFO")


def main():
    setup_logger(enable_file_logging=True, enable_debug=False)
    logger.info("Hello from image-renamer!")


if __name__ == "__main__":
    main()
